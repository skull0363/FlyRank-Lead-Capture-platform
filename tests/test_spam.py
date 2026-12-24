from app.models import Job, Submission
from app.services.spam import spam_reason
from tests.conftest import PUBLIC_IP, make_client, submit


def test_spam_rules():
    assert spam_reason("http://bot.example", 9000) == "honeypot"
    assert spam_reason(None, 200) == "too_fast"
    assert spam_reason("", 5000) is None
    assert spam_reason(None, None) is None  # no timing info is not evidence of a bot


def test_honeypot_looks_like_success_but_is_flagged(app, widget, db, geo):
    with make_client(app, ip=PUBLIC_IP) as c:
        r = submit(c, widget["public_key"], hp="https://cheap-pills.example")
    assert r.status_code == 201  # same response as a real lead: the bot learns nothing
    row = db.query(Submission).one()
    assert (row.is_spam, row.spam_reason) == (True, "honeypot")
    assert db.query(Job).count() == 0   # no confirmation email for spam
    assert geo.a.calls == []            # no paid lookups for spam


def test_too_fast_is_flagged(client, widget, db):
    assert submit(client, widget["public_key"], elapsed_ms=200).status_code == 201
    assert db.query(Submission).one().spam_reason == "too_fast"


def test_spam_hidden_from_dashboard_by_default(client, owner, widget):
    submit(client, widget["public_key"], hp="x")
    submit(client, widget["public_key"])
    assert len(client.get("/dashboard/submissions", headers=owner).json()["items"]) == 1
    all_rows = client.get("/dashboard/submissions?include_spam=true", headers=owner).json()["items"]
    assert sorted(i["is_spam"] for i in all_rows) == [False, True]
