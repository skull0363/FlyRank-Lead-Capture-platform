import logging
from datetime import timedelta

from app.clock import utcnow
from app.db import get_sessionmaker
from app.models import Job, Submission
from app.repositories import jobs as job_repo
from app.worker import process_one, send_confirmation
from tests.conftest import create_widget, submit
from tests.fakes import FakeNotifier


def make_due(db):
    db.query(Job).update({Job.run_after: utcnow() - timedelta(seconds=1)})
    db.commit()


def test_submission_and_job_are_written_together(client, widget, db):
    assert submit(client, widget["public_key"]).status_code == 201
    job = db.query(Job).one()
    sub = db.query(Submission).one()
    assert (job.kind, job.payload, job.status) == ("send_confirmation", {"submission_id": sub.id}, "pending")


def test_no_email_field_means_no_job(client, owner, db):
    w = create_widget(client, owner, fields=[{"name": "name", "label": "Name", "type": "text",
                                              "required": True}])
    submit(client, w["public_key"], {"name": "Ada"})
    assert db.query(Job).count() == 0


def test_failing_notifier_retries_then_dies_without_breaking_the_submission(client, widget, db, caplog):
    assert submit(client, widget["public_key"]).status_code == 201  # visitor still gets success
    notifier = FakeNotifier(fail=True)

    assert process_one(get_sessionmaker(), notifier) is True
    db.expire_all()
    job = db.query(Job).one()
    assert (job.status, job.attempts) == ("pending", 1)
    assert job.run_after > utcnow()  # backoff: not immediately retried
    assert "smtp is down" in job.last_error

    with caplog.at_level(logging.ERROR, logger="app.worker"):
        for _ in range(4):
            make_due(db)
            process_one(get_sessionmaker(), notifier)
    db.expire_all()
    job = db.query(Job).one()
    assert (job.status, job.attempts) == ("dead", 5)
    assert any("is dead after 5 attempts" in r.message for r in caplog.records)
    assert process_one(get_sessionmaker(), notifier) is False  # dead jobs are never picked up again


def test_working_notifier_sends_exactly_once(client, widget, db):
    submit(client, widget["public_key"], {"email": "ada@example.com"})
    notifier = FakeNotifier()
    assert process_one(get_sessionmaker(), notifier) is True
    db.expire_all()
    assert db.query(Job).one().status == "succeeded"
    sub = db.query(Submission).one()
    assert sub.confirmation_sent_at is not None
    assert notifier.sent == [("ada@example.com", "Join the newsletter")]
    # At-least-once delivery means a job can run twice; the handler makes that harmless.
    send_confirmation(db, {"submission_id": sub.id}, notifier)
    assert len(notifier.sent) == 1


def test_stale_running_jobs_are_released(client, widget, db):
    submit(client, widget["public_key"])
    db.query(Job).update({Job.status: "running", Job.locked_at: utcnow() - timedelta(minutes=10)})
    db.commit()
    assert job_repo.release_stale(db) == 1
    db.expire_all()
    assert db.query(Job).one().status == "pending"


def test_failed_notifications_show_in_stats(client, owner, widget, db):
    submit(client, widget["public_key"])
    db.query(Job).update({Job.status: "dead"})
    db.commit()
    assert client.get("/dashboard/stats", headers=owner).json()["failed_notifications"] == 1
