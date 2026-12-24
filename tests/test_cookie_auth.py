from app.api.deps import SESSION_COOKIE

CREDS = {"email": "owner@example.com", "password": "correct-horse-1"}


def login_with_cookie(client):
    r = client.post("/auth/register", json={"name": "Owner", **CREDS})
    assert r.status_code == 201
    r = client.post("/auth/login", json=CREDS)
    assert r.status_code == 200
    return r


def test_login_sets_an_httponly_samesite_cookie_and_hides_the_token(client):
    r = login_with_cookie(client)
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "access_token" not in r.json()
    assert client.get("/auth/me").json()["email"] == CREDS["email"]


def test_cookie_write_without_csrf_header_is_refused(client):
    login_with_cookie(client)
    widget = client.post("/widgets", headers={"X-Requested-With": "dashboard"}, json={
        "type": "signup", "title": "W", "fields": [{"name": "email", "label": "Email", "type": "email"}],
    }).json()
    r = client.delete(f"/widgets/{widget['id']}")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_check_failed"
    ok = client.delete(f"/widgets/{widget['id']}", headers={"X-Requested-With": "dashboard"})
    assert ok.status_code == 204


def test_logout_clears_the_cookie(client):
    login_with_cookie(client)
    client.post("/auth/logout", headers={"X-Requested-With": "dashboard"})
    assert SESSION_COOKIE not in client.cookies
    assert client.get("/auth/me").status_code == 401
