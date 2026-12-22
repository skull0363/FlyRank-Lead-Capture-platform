import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterIn
from app.services.passwords import hash_password, verify_password


def test_hash_and_verify_round_trip():
    stored = hash_password("correct-horse-1")
    assert verify_password("correct-horse-1", stored)
    assert not verify_password("wrong-horse-1", stored)


def test_verify_never_raises_for_long_input():
    stored = hash_password("correct-horse-1")
    assert verify_password("x" * 200, stored) is False  # bcrypt 5 would raise ValueError


def test_schema_rejects_passwords_over_72_bytes():
    # 37 characters, but "é" is 2 bytes in UTF-8, so this is 74 bytes.
    with pytest.raises(ValidationError, match="72 bytes"):
        RegisterIn(name="A", email="a@example.com", password="é" * 37)


def test_schema_accepts_exactly_72_bytes():
    RegisterIn(name="A", email="a@example.com", password="é" * 36)  # 72 bytes
