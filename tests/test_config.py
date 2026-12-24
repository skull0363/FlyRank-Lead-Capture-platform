import pytest
from pydantic import ValidationError

from app.config import Settings


def test_missing_database_url_refuses_to_start(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


def test_weak_jwt_secret_refuses_to_start(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "replace-me")
    with pytest.raises(ValidationError, match="jwt_secret"):
        Settings(_env_file=None)
