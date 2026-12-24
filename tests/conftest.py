"""Shared test setup.

Tests run against a real database chosen by TEST_DATABASE_URL (Postgres by default;
`sqlite:///./test.db` also works for a quick local run). It is NEVER the DATABASE_URL
from your .env: these fixtures delete every row after each test.

App modules are imported inside fixtures, not at the top of this file, so pure unit
tests (passwords, origins, spam...) run even before the whole app exists.
"""

import os

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql://test:test@localhost:5433/test")
os.environ["ENV"] = "test"
os.environ["RATE_LIMIT_STORAGE"] = "memory://"
os.environ["FORCE_EMAIL_FAILURE"] = "false"
os.environ["REQUIRE_ORIGIN_ON_SUBMIT"] = "false"
os.environ.setdefault("JWT_SECRET", "test-only-jwt-secret-that-is-at-least-32-chars")
os.environ.setdefault("IP_HASH_SECRET", "test-only-ip-hash-secret-at-least-32-chars")

import pytest  # noqa: E402

SHOP = "https://shop.example"
DEFAULT_IP = "203.0.113.7"  # TEST-NET-3: reserved for examples, and not a public IP
PUBLIC_IP = "8.8.8.8"  # a public address, so geo enrichment runs (against the fakes)

DEFAULT_FIELDS = [
    {"name": "name", "label": "Your name", "type": "text", "required": False},
    {"name": "email", "label": "Email", "type": "email", "required": True},
]


def alembic_config():
    from alembic.config import Config

    cfg = Config("alembic.ini")
    cfg.attributes["configure_logger"] = False  # keep pytest's log capture working
    return cfg


def wipe_tables() -> None:
    from app.db import get_engine
    from app.models import Base

    with get_engine().begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):  # children before parents
            conn.execute(table.delete())


@pytest.fixture(scope="session")
def migrated():
    """Build the schema with the real migrations, so every test run also tests them."""
    from alembic import command

    cfg = alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture()
def db(migrated):
    from app.db import get_sessionmaker

    session = get_sessionmaker()()
    yield session
    session.close()
    wipe_tables()  # every test starts with empty tables, whatever ran before it


@pytest.fixture()
def geo():
    from tests.fakes import FakeGeoProvider

    class Geo:
        a = FakeGeoProvider("provider_a", "Portugal", "Lisbon")
        b = FakeGeoProvider("provider_b", "Spain", "Madrid")

    return Geo


@pytest.fixture()
def app(db, geo):
    from app.api.deps import get_geo_chain
    from app.limiter import limiter
    from app.main import create_app
    from app.services.geo import GeoChain

    limiter.reset()  # rate-limit counters never leak between tests
    application = create_app()
    application.dependency_overrides[get_geo_chain] = lambda: GeoChain([geo.a, geo.b])
    yield application
    application.dependency_overrides.clear()


def make_client(app, ip: str = DEFAULT_IP, **kwargs):
    from fastapi.testclient import TestClient

    return TestClient(app, client=(ip, 50000), **kwargs)


@pytest.fixture()
def client(app):
    with make_client(app) as c:
        yield c


def register(
    client, email: str = "owner@example.com", password: str = "correct-horse-1", name: str = "Owner"
) -> dict:
    """Create a tenant and return Bearer auth headers for it."""
    r = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    client.cookies.clear()  # tests use Bearer tokens unless they test cookies on purpose
    r = client.post("/auth/token", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def owner(client):
    return register(client)


def create_widget(client, headers, *, fields=None, allowed_origins=(SHOP,), **overrides) -> dict:
    body = {
        "type": "signup",
        "title": "Join the newsletter",
        "button_text": "Sign up",
        "fields": fields or DEFAULT_FIELDS,
        "allowed_origins": list(allowed_origins),
        "display_options": {"theme": "light", "success_message": "Thanks!"},
        **overrides,
    }
    r = client.post("/widgets", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def widget(client, owner):
    return create_widget(client, owner)


def submit(
    client,
    key: str,
    data: dict | None = None,
    *,
    origin: str | None = SHOP,
    idempotency_key: str | None = None,
    **extra,
):
    headers = {}
    if origin:
        headers["Origin"] = origin
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    body = {"data": data if data is not None else {"email": "ada@example.com"}, "elapsed_ms": 5000, **extra}
    return client.post(f"/v1/w/{key}/submissions", json=body, headers=headers)
