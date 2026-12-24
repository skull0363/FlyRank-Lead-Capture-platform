from app.config import get_settings
from app.models import Submission
from tests.conftest import SHOP, create_widget, make_client, submit

EVIL = "https://evil.example"


def preflight(client, key, origin, headers="content-type, idempotency-key"):
    return client.options(
        f"/v1/w/{key}/submissions",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": headers,
        },
    )


def test_preflight_from_allowed_origin(client, widget):
    r = preflight(client, widget["public_key"], SHOP)
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == SHOP
    assert r.headers["access-control-allow-methods"] == "POST"
    assert r.headers["access-control-allow-headers"] == "Content-Type, Idempotency-Key"
    assert r.headers["access-control-max-age"] == "600"
    assert r.headers["vary"] == "Origin"


def test_preflight_refusals(client, widget):
    key = widget["public_key"]
    for r in (
        preflight(client, key, EVIL),
        preflight(client, key, SHOP, headers="content-type, x-evil"),
        preflight(client, key, "null"),
    ):
        assert r.status_code == 403
        assert "access-control-allow-origin" not in r.headers


def test_disallowed_origin_cannot_submit(client, widget, db):
    r = submit(client, widget["public_key"], origin=EVIL)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "origin_not_allowed"
    assert "access-control-allow-origin" not in r.headers
    assert db.query(Submission).count() == 0


def test_errors_from_an_allowed_origin_carry_cors_headers(app, client, widget):
    key = widget["public_key"]
    invalid = submit(client, key, {"email": "nope"})
    assert invalid.status_code == 400
    assert invalid.headers["access-control-allow-origin"] == SHOP  # the widget can read its 400

    too_big = client.post(
        f"/v1/w/{key}/submissions",
        content=b"x" * 20_000,
        headers={"Content-Type": "application/json", "Origin": SHOP},
    )
    assert too_big.status_code == 413
    assert too_big.headers["access-control-allow-origin"] == SHOP

    with make_client(app, ip="198.51.100.40") as c:
        responses = [submit(c, key) for _ in range(6)]
    assert responses[-1].status_code == 429
    assert responses[-1].headers["access-control-allow-origin"] == SHOP


def test_widget_with_no_domains_is_closed(client, owner):
    closed = create_widget(client, owner, allowed_origins=())
    assert submit(client, closed["public_key"], origin=SHOP).status_code == 403
    assert preflight(client, closed["public_key"], SHOP).status_code == 403


def test_platform_origin_may_preview_config_but_not_submit(client, widget):
    platform = "http://localhost:8000"
    r = client.get(f"/v1/w/{widget['public_key']}/config", headers={"Origin": platform})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == platform
    assert submit(client, widget["public_key"], origin=platform).status_code == 403


def test_changing_domains_takes_effect_immediately_in_this_process(client, owner, widget):
    assert submit(client, widget["public_key"], origin="https://new.example").status_code == 403
    client.put(
        f"/widgets/{widget['id']}",
        headers=owner,
        json={
            "type": "signup",
            "title": "W",
            "fields": widget["fields"],
            "allowed_origins": [SHOP, "https://new.example"],
        },
    )
    assert submit(client, widget["public_key"], origin="https://new.example").status_code == 201


def test_requests_without_origin_follow_the_setting(client, widget, monkeypatch):
    assert submit(client, widget["public_key"], origin=None).status_code == 201  # curl, servers
    monkeypatch.setattr(get_settings(), "require_origin_on_submit", True)
    r = submit(client, widget["public_key"], origin=None)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "origin_required")


def test_admin_routes_get_no_cors(client, owner):
    r = client.get("/widgets", headers={**owner, "Origin": SHOP})
    assert "access-control-allow-origin" not in r.headers
