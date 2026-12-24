"""Proves the data migrations work on rows that existed before them."""

import json

import pytest
from alembic import command
from sqlalchemy import inspect, text

from app.config import get_settings
from app.services.privacy import hash_ip
from tests.conftest import alembic_config, wipe_tables


@pytest.fixture()
def at_revision_0001(migrated):
    from app.db import get_engine

    cfg = alembic_config()
    wipe_tables()
    command.downgrade(cfg, "0001")
    yield get_engine(), cfg
    # Leave the database exactly as other tests expect it: at head, and empty.
    command.upgrade(cfg, "head")
    wipe_tables()


def test_old_rows_survive_every_migration(at_revision_0001):
    engine, cfg = at_revision_0001
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO tenants (id, name, email, password_hash, created_at) "
                "VALUES ('t1', 'Old', 'old@example.com', 'x', CURRENT_TIMESTAMP)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO widgets (id, tenant_id, type, title, fields, button_text, display_options, "
                "version, created_at, updated_at) VALUES ('w1', 't1', 'signup', 'Old widget', :fields, 'Go', "
                "'{}', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {"fields": json.dumps([{"name": "work_email", "type": "email", "required": True}])},
        )
        conn.execute(
            text(
                "INSERT INTO submissions (id, tenant_id, widget_id, data, ip_address, is_spam, created_at) "
                "VALUES ('s1', 't1', 'w1', '{}', '8.8.8.8', TRUE, CURRENT_TIMESTAMP)"
            )
        )

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        fields = conn.execute(text("SELECT fields FROM widgets WHERE id = 'w1'")).scalar_one()
        fields = json.loads(fields) if isinstance(fields, str) else fields
        assert fields[0]["label"] == "Work email"  # 0003
        ip_hash, reason = conn.execute(
            text("SELECT ip_hash, spam_reason FROM submissions WHERE id = 's1'")
        ).one()
        assert ip_hash == hash_ip("8.8.8.8", get_settings().ip_hash_secret)  # 0006
        assert reason == "honeypot"  # 0007
        key, origins = conn.execute(
            text("SELECT public_key, allowed_origins FROM widgets WHERE id = 'w1'")
        ).one()
        assert key.startswith("wk_")  # 0008
        assert (json.loads(origins) if isinstance(origins, str) else origins) == []
        assert conn.execute(text("SELECT token_version FROM tenants")).scalar_one() == 0  # 0009
    columns = {c["name"] for c in inspect(engine).get_columns("submissions")}
    assert "ip_address" not in columns


def test_full_downgrade_and_upgrade(at_revision_0001):
    _, cfg = at_revision_0001
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
