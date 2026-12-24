from app.models import Submission
from tests.conftest import DEFAULT_FIELDS, SHOP, create_widget, submit


def test_create_returns_key_and_snippet(widget):
    assert widget["public_key"].startswith("wk_")
    assert f'data-widget-key="{widget["public_key"]}"' in widget["snippet"]
    assert widget["snippet"].startswith('<script async src="http://localhost:8000/v1/loader.js"')
    assert "tenant_id" not in widget


def test_widget_validation(client, owner):
    base = {"type": "signup", "title": "T", "fields": DEFAULT_FIELDS}
    dup = {**base, "fields": DEFAULT_FIELDS + [DEFAULT_FIELDS[1]]}
    assert client.post("/widgets", json=dup, headers=owner).status_code == 422
    bad_name = {**base, "fields": [{"name": "<b>x</b>", "label": "X", "type": "text"}]}
    assert client.post("/widgets", json=bad_name, headers=owner).status_code == 422
    extra = {**base, "tenant_id": "someone-else"}  # mass assignment attempt
    assert client.post("/widgets", json=extra, headers=owner).status_code == 422
    too_many = {**base, "fields": [{"name": f"f{i}", "label": "F", "type": "text"} for i in range(21)]}
    assert client.post("/widgets", json=too_many, headers=owner).status_code == 422


def test_allowed_origins_are_normalised_and_checked_per_entry(client, owner):
    w = create_widget(
        client, owner, allowed_origins=["https://Shop.example:443/", SHOP, "https://*.Blog.example"]
    )
    assert w["allowed_origins"] == [SHOP, "https://*.blog.example"]
    r = client.post(
        "/widgets",
        headers=owner,
        json={
            "type": "signup",
            "title": "T",
            "fields": DEFAULT_FIELDS,
            "allowed_origins": [SHOP, "not-an-origin", "https://x.example/path"],
        },
    )
    assert r.status_code == 422
    assert set(r.json()["error"]["details"]["fields"]) == {"allowed_origins.1", "allowed_origins.2"}


def test_update_bumps_version(client, owner, widget):
    body = {"type": "cta", "title": "New title", "fields": DEFAULT_FIELDS, "allowed_origins": [SHOP]}
    r = client.put(f"/widgets/{widget['id']}", json=body, headers=owner)
    assert r.status_code == 200
    assert (r.json()["title"], r.json()["version"]) == ("New title", widget["version"] + 1)


def test_soft_delete_keeps_leads(client, owner, widget, db):
    assert submit(client, widget["public_key"]).status_code == 201
    assert client.delete(f"/widgets/{widget['id']}", headers=owner).status_code == 204
    assert client.get(f"/v1/w/{widget['public_key']}/config").status_code == 404
    assert submit(client, widget["public_key"]).status_code == 404
    assert client.get("/widgets", headers=owner).json() == []
    items = client.get("/dashboard/submissions", headers=owner).json()["items"]
    assert len(items) == 1 and items[0]["widget_deleted"] is True
    assert db.query(Submission).count() == 1


def test_rotate_key_cuts_off_the_old_key(client, owner, widget):
    old = widget["public_key"]
    r = client.post(f"/widgets/{widget['id']}/rotate-key", headers=owner)
    new = r.json()["public_key"]
    assert new != old and new in r.json()["snippet"]
    assert client.get(f"/v1/w/{old}/config").status_code == 404
    assert submit(client, old).status_code == 404
    assert submit(client, new).status_code == 201


def test_list_shows_lead_counts(client, owner, widget):
    submit(client, widget["public_key"])
    submit(client, widget["public_key"], hp="bot")  # spam is not a lead
    [listed] = client.get("/widgets", headers=owner).json()
    assert listed["leads"] == 1
