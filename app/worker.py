"""Background worker: runs jobs written by the transactional outbox.

Run it with `python -m app.worker`. Several workers can run at once:
FOR UPDATE SKIP LOCKED makes sure each job is claimed by only one of them.
"""

import logging
import random
import signal
import time
from datetime import timedelta

from app.clock import utcnow
from app.config import get_settings
from app.db import get_sessionmaker
from app.logging_setup import configure_logging
from app.models import Job, Submission, Widget
from app.repositories import jobs as job_repo
from app.services.notify import Notifier, build_notifier
from app.services.submissions import first_email

log = logging.getLogger("app.worker")

MAX_BACKOFF_SECONDS = 3600


def send_confirmation(session, payload: dict, notifier: Notifier) -> None:
    """Idempotent: if the email was already sent, running the job again does nothing."""
    submission = session.get(Submission, payload["submission_id"])
    if submission is None or submission.confirmation_sent_at is not None:
        return
    widget = session.get(Widget, submission.widget_id)
    to = first_email(widget.fields, submission.data)
    if to:
        notifier.send_confirmation(to, widget.title)
    submission.confirmation_sent_at = utcnow()
    session.commit()


HANDLERS = {"send_confirmation": send_confirmation}


def backoff_seconds(attempts: int) -> float:
    """10s, 20s, 40s... capped at an hour, with +/-20% jitter."""
    delay = min(10 * 2 ** (attempts - 1), MAX_BACKOFF_SECONDS)
    return delay * random.uniform(0.8, 1.2)


def mark_failed(session, job: Job, error: Exception) -> None:
    job.last_error = repr(error)[:2000]
    if job.attempts >= job.max_attempts:
        job.status = "dead"
        log.error("job %s (%s) is dead after %d attempts: %s", job.id, job.kind, job.attempts, job.last_error)
    else:
        job.status = "pending"
        job.locked_at = None
        job.run_after = utcnow() + timedelta(seconds=backoff_seconds(job.attempts))
        log.warning(
            "job %s (%s) failed, attempt %d of %d; retrying at %s",
            job.id,
            job.kind,
            job.attempts,
            job.max_attempts,
            job.run_after.isoformat(),
        )
    session.commit()


def run_job(session, job: Job, notifier: Notifier) -> None:
    try:
        HANDLERS[job.kind](session, job.payload, notifier)
    except Exception as exc:  # any handler failure is recorded and retried
        session.rollback()  # discard the handler's partial work; the job row reloads
        mark_failed(session, job, exc)
        return
    job.status = "succeeded"
    job.locked_at = None
    session.commit()


def process_one(session_factory, notifier: Notifier) -> bool:
    """Claim and run one job. Returns False when there was nothing to do."""
    with session_factory() as session:
        job = job_repo.claim_next(session)
        if job is None:
            return False
        run_job(session, job, notifier)
        return True


def main() -> None:
    configure_logging()
    settings = get_settings()
    notifier = build_notifier(settings)
    session_factory = get_sessionmaker()
    stopping = False

    def request_stop(signum, _frame):
        nonlocal stopping
        log.info("signal %s received: finishing the current job, then exiting", signum)
        stopping = True

    signal.signal(signal.SIGTERM, request_stop)  # `docker stop` sends SIGTERM
    signal.signal(signal.SIGINT, request_stop)  # Ctrl+C

    log.info("worker started")
    last_recovery = 0.0
    while not stopping:
        if time.monotonic() - last_recovery > 60:
            with session_factory() as session:
                released = job_repo.release_stale(session)
            if released:
                log.warning("released %d stale job(s)", released)
            last_recovery = time.monotonic()
        if not process_one(session_factory, notifier):
            time.sleep(1)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
