from tests.conftest import SHOP


def test_oversized_body_is_413_before_parsing(client, widget):
    big = b'{"data": {"email": "' + b"a" * 20_000 + b'"}}'
    r = client.post(
        f"/v1/w/{widget['public_key']}/submissions",
        content=big,
        headers={"Content-Type": "application/json", "Origin": SHOP},
    )
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "payload_too_large"


def test_chunked_body_is_411(client, widget):
    def chunks():
        yield b'{"data": {"email": "a@example.com"}}'

    r = client.post(
        f"/v1/w/{widget['public_key']}/submissions",
        content=chunks(),
        headers={"Content-Type": "application/json", "Origin": SHOP},
    )
    assert r.status_code == 411
    assert r.json()["error"]["code"] == "length_required"


def test_limit_applies_to_admin_routes_too(client, owner):
    r = client.post(
        "/widgets", content=b"{" + b" " * 20_000 + b"}", headers={**owner, "Content-Type": "application/json"}
    )
    assert r.status_code == 413
