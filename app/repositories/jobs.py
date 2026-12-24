from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models import Job


def enqueue(session: Session, kind: str, payload: dict, tenant_id: str | None = None) -> Job:
    """Adds the job to the caller's transaction. Never commits: the caller decides."""
    job = Job(kind=kind, payload=payload, tenant_id=tenant_id, run_after=utcnow())
    session.add(job)
    return job


def claim_next(session: Session) -> Job | None:
    now = utcnow()
    job = session.execute(
        select(Job)
        .where(Job.status == "pending", Job.run_after <= now)
        .order_by(Job.run_after)
        .limit(1)
        .with_for_update(skip_locked=True)  # other workers skip this row instead of waiting
    ).scalar_one_or_none()
    if job is None:
        session.rollback()  # end the read transaction
        return None
    job.status = "running"
    job.locked_at = now
    job.attempts += 1
    session.commit()  # releases the row lock; status now says "mine"
    return job


def release_stale(session: Session, older_than: timedelta = timedelta(minutes=5)) -> int:
    """Jobs whose worker died mid-run go back to the queue."""
    result = session.execute(
        update(Job)
        .where(Job.status == "running", Job.locked_at < utcnow() - older_than)
        .values(status="pending", locked_at=None)
    )
    session.commit()
    return result.rowcount


def count_dead_for_tenant(session: Session, tenant_id: str) -> int:
    return session.execute(
        select(func.count()).select_from(Job).where(Job.tenant_id == tenant_id, Job.status == "dead")
    ).scalar_one()
