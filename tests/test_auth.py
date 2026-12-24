from datetime import timedelta

import jwt

from app.clock import utcnow
from app.config import get_settings
from app.services.tokens import create_token
from tests.conftest import make_client, register


def tenant_id(client, headers):
    return client.get("/auth/me", headers=headers).json()["id"]


def test_register_then_get_token(client):
    headers = register(client)
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "owner@example.com"
    assert "password_hash" not in me.json()


def test_duplicate_email_is_409(client):
    register(client)
    r = client.post("/auth/register", json={"name": "B", "email": "OWNER@example.com",
                                            "password": "another-pass-1"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_73_byte_password_is_a_validation_error_not_a_500(client):
    r = client.post("/auth/register", json={"name": "A", "email": "a@example.com", "password": "é" * 37})
    assert r.status_code == 422
    assert "password" in r.json()["error"]["details"]["fields"]


def test_wrong_password_and_unknown_email_look_identical(client):
    register(client)
    wrong = client.post("/auth/token", json={"email": "owner@example.com", "password": "nope-nope-1"})
    unknown = client.post("/auth/token", json={"email": "ghost@example.com", "password": "nope-nope-1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"] == "invalid_credentials"


def test_expired_token_is_401(client):
    headers = register(client)
    tid = tenant_id(client, headers)
    old = create_token(tid, 0, get_settings().jwt_secret, ttl_hours=1, now=utcnow() - timedelta(hours=2))
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_token_signed_with_another_secret_is_401(client):
    tid = tenant_id(client, register(client))
    forged = create_token(tid, 0, "not-the-real-secret-" * 3, ttl_hours=1, now=utcnow())
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_alg_none_token_is_401(client):
    tid = tenant_id(client, register(client))
    now = int(utcnow().timestamp())
    unsigned = jwt.encode({"sub": tid, "tv": 0, "iat": now, "exp": now + 3600}, key=None, algorithm="none")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_logout_all_revokes_old_tokens(client):
    headers = register(client)
    assert client.post("/auth/logout-all", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401
    fresh = client.post("/auth/token", json={"email": "owner@example.com", "password": "correct-horse-1"})
    new_headers = {"Authorization": f"Bearer {fresh.json()['access_token']}"}
    assert client.get("/auth/me", headers=new_headers).status_code == 200


def test_login_is_rate_limited_per_ip(app, client):
    register(client)
    bad = {"email": "owner@example.com", "password": "wrong-pass-1"}
    with make_client(app, ip="198.51.100.10") as attacker:
        codes = [attacker.post("/auth/token", json=bad).status_code for _ in range(11)]
        assert codes == [401] * 10 + [429]
        blocked = attacker.post("/auth/token", json=bad)
        assert blocked.json()["error"]["code"] == "rate_limited"
        assert int(blocked.headers["Retry-After"]) > 0
    with make_client(app, ip="198.51.100.20") as someone_else:  # a different IP is unaffected
        assert someone_else.post("/auth/token", json=bad).status_code == 401
