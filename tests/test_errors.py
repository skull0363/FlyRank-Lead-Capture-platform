from tests.conftest import make_client


def test_unknown_route_uses_the_envelope(client):
    r = client.get("/nope")
    assert r.status_code == 404
    body = r.json()
    assert body["error"]["code"] == "not_found"
    assert body["request_id"] == r.headers["X-Request-ID"]


def test_wrong_method_uses_the_envelope(client):
    r = client.delete("/healthz")
    assert (r.status_code, r.json()["error"]["code"]) == (405, "method_not_allowed")


def test_unhandled_exception_is_500_without_internals(app):
    def explode():
        raise RuntimeError("SELECT secret FROM internals")

    app.add_api_route("/test-only/explode", explode)
    with make_client(app, raise_server_exceptions=False) as c:
        r = c.get("/test-only/explode")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "internal_error"
    assert "SELECT" not in r.text and "Traceback" not in r.text
    assert r.json()["request_id"]


def test_request_id_is_reused_when_safe_and_replaced_when_not(client):
    assert client.get("/healthz", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"
    replaced = client.get("/healthz", headers={"X-Request-ID": "<script>"}).headers["X-Request-ID"]
    assert replaced != "<script>" and len(replaced) == 36


def test_health_endpoints(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}
