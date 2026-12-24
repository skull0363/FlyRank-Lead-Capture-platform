from app.config import get_settings
from tests.conftest import make_client, submit


def test_sixth_submission_from_one_ip_is_429_and_others_are_unaffected(app, widget):
    with make_client(app, ip="198.51.100.1") as a:
        codes = [submit(a, widget["public_key"]).status_code for _ in range(6)]
        assert codes == [201] * 5 + [429]
        blocked = submit(a, widget["public_key"])
        assert blocked.json()["error"]["code"] == "rate_limited"
        assert int(blocked.headers["Retry-After"]) > 0
    with make_client(app, ip="198.51.100.2") as b:
        assert submit(b, widget["public_key"]).status_code == 201


def test_per_widget_limit_caps_many_ips(app, widget, monkeypatch):
    monkeypatch.setattr(get_settings(), "submit_limit_per_widget", "3/minute")
    codes = []
    for i in range(5):  # five different IPs: each far under its own per-IP limit
        with make_client(app, ip=f"198.51.100.{10 + i}") as c:
            codes.append(submit(c, widget["public_key"]).status_code)
    assert codes == [201, 201, 201, 429, 429]
