from sqlalchemy import inspect

from app.config import get_settings
from app.models import Submission
from app.services.geo import GeoChain, is_public_ip
from app.services.privacy import hash_ip
from tests.conftest import PUBLIC_IP, make_client, submit
from tests.fakes import FakeGeoProvider


def test_is_public_ip():
    assert is_public_ip("8.8.8.8") and is_public_ip("2001:4860:4860::8888")
    for ip in ("127.0.0.1", "::1", "192.168.1.5", "10.0.0.1", "169.254.1.1", "testclient", "", None):
        assert not is_public_ip(ip)


def test_chain_falls_through_in_order():
    a, b = FakeGeoProvider("a"), FakeGeoProvider("b")
    a.up = False
    assert GeoChain([a, b]).enrich("8.8.8.8").source == "b"
    b.up = False
    assert GeoChain([a, b]).enrich("8.8.8.8") is None


def submit_from_public_ip(app, widget):
    with make_client(app, ip=PUBLIC_IP) as c:
        return submit(c, widget["public_key"])


def test_provider_a_down_falls_back_to_b(app, widget, geo, db):
    geo.a.up = False
    assert submit_from_public_ip(app, widget).status_code == 201
    row = db.query(Submission).one()
    assert (row.country, row.city, row.geo_source) == ("Spain", "Madrid", "provider_b")


def test_both_down_still_stores_the_lead(app, widget, geo, db):
    geo.a.up = geo.b.up = False
    assert submit_from_public_ip(app, widget).status_code == 201
    row = db.query(Submission).one()
    assert (row.country, row.city, row.geo_source) == (None, None, None)


def test_private_ip_never_reaches_a_provider(client, widget, geo):
    submit(client, widget["public_key"])  # the default test client IP is not public
    assert geo.a.calls == [] and geo.b.calls == []


def test_ip_is_stored_only_as_an_hmac(app, widget, db):
    submit_from_public_ip(app, widget)
    row = db.query(Submission).one()
    assert row.ip_hash == hash_ip(PUBLIC_IP, get_settings().ip_hash_secret)
    columns = {c["name"] for c in inspect(db.get_bind()).get_columns("submissions")}
    assert "ip_address" not in columns
