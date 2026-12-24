from app.models import Submission
from tests.conftest import create_widget, submit

FORM = [
    {"name": "name", "label": "Name", "type": "text", "required": True},
    {"name": "email", "label": "Email", "type": "email", "required": True},
    {"name": "message", "label": "Message", "type": "textarea", "required": False},
]


def test_valid_submission_is_stored_clean(client, widget, db):
    r = submit(client, widget["public_key"], {"name": "  Ada  ", "email": "Ada@EXAMPLE.com"})
    assert r.status_code == 201
    assert r.json()["status"] == "received"
    row = db.query(Submission).one()
    assert row.data == {"name": "Ada", "email": "Ada@example.com"}  # trimmed, domain normalised
    assert row.origin == "https://shop.example"


def test_contract_violations_are_400_with_every_problem_listed(client, owner, db):
    key = create_widget(client, owner, fields=FORM)["public_key"]
    r = submit(client, key, {"email": "not-an-email", "colour": "red"})
    assert r.status_code == 400
    body = r.json()["error"]
    assert body["code"] == "validation_failed"  # several kinds of problem at once
    assert body["details"]["fields"] == {
        "colour": "unknown_field",
        "email": "invalid_email",
        "name": "required",
    }
    assert db.query(Submission).count() == 0


def test_single_problem_gets_a_specific_code(client, owner):
    key = create_widget(client, owner, fields=FORM)["public_key"]
    cases = [
        ({"name": "A", "email": "a@example.com", "extra": "x"}, "unknown_fields"),
        ({"email": "a@example.com"}, "missing_required_fields"),
        ({"name": "A", "email": "nope"}, "invalid_email"),
        ({"name": "A" * 501, "email": "a@example.com"}, "field_too_long"),
        ({"name": "   ", "email": "a@example.com"}, "missing_required_fields"),
    ]
    for data, code in cases:
        r = submit(client, key, data)
        assert (r.status_code, r.json()["error"]["code"]) == (400, code), data


def test_shape_violations_are_422(client, widget):
    key = widget["public_key"]
    assert submit(client, key, {"email": {"nested": "x"}}).status_code == 422
    assert submit(client, key, {"email": 42}).status_code == 422
    assert submit(client, key, {f"k{i}": "v" for i in range(31)}).status_code == 422
    assert submit(client, key, {"email": "a@example.com"}, widget_id="smuggled").status_code == 422
    r = client.post(
        f"/v1/w/{key}/submissions",
        content=b"{not json",
        headers={"Content-Type": "application/json", "Origin": "https://shop.example"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_unknown_widget_is_404(client):
    r = submit(client, "wk_doesnotexist123", origin=None)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "widget_not_found"


def test_idempotent_retry_returns_the_original(client, widget, db):
    first = submit(client, widget["public_key"], idempotency_key="abc-123")
    again = submit(client, widget["public_key"], idempotency_key="abc-123")
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["id"] == first.json()["id"]
    assert again.headers["Idempotent-Replayed"] == "true"
    assert db.query(Submission).count() == 1


def test_key_reused_with_different_data_is_409(client, widget):
    submit(client, widget["public_key"], {"email": "a@example.com"}, idempotency_key="k1")
    r = submit(client, widget["public_key"], {"email": "b@example.com"}, idempotency_key="k1")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "idempotency_key_reused"


def test_bad_idempotency_key_is_400(client, widget):
    r = submit(client, widget["public_key"], idempotency_key="has spaces!")
    assert r.json()["error"]["code"] == "invalid_idempotency_key"


def test_without_a_key_every_post_is_new(client, widget, db):
    submit(client, widget["public_key"])
    submit(client, widget["public_key"])
    assert db.query(Submission).count() == 2


def test_race_between_identical_retries_is_caught_by_the_constraint(client, widget, db, monkeypatch):
    """Simulate two retries passing the pre-check at once: the unique constraint decides."""
    from app.repositories import submissions as repo

    first = submit(client, widget["public_key"], idempotency_key="race-1")
    real_find = repo.find_by_idempotency_key
    calls = {"n": 0}

    def find_misses_once(session, widget_id, key):
        calls["n"] += 1
        return None if calls["n"] == 1 else real_find(session, widget_id, key)

    monkeypatch.setattr(repo, "find_by_idempotency_key", find_misses_once)
    second = submit(client, widget["public_key"], idempotency_key="race-1")
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert db.query(Submission).count() == 1
