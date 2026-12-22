from functools import lru_cache

import bcrypt

MAX_BCRYPT_BYTES = 72


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    candidate = password.encode("utf-8")
    if len(candidate) > MAX_BCRYPT_BYTES:
        return False  # can never match a stored hash; bcrypt 5 would raise instead
    return bcrypt.checkpw(candidate, password_hash.encode("ascii"))


@lru_cache
def dummy_hash() -> str:
    """A real hash of a random password, so 'unknown email' costs the same as 'wrong password'."""
    return hash_password("timing-equaliser-not-a-real-password")
