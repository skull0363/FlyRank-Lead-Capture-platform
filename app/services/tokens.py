from datetime import datetime, timedelta

import jwt

from app.errors import Unauthenticated

ALGORITHM = "HS256"


def create_token(tenant_id: str, token_version: int, secret: str, ttl_hours: int,
                 now: datetime) -> str:
    payload = {
        "sub": tenant_id,
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=ttl_hours)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_token(token: str, secret: str) -> dict:
    try:
        # algorithms=[...] is pinned: the token's own "alg" header is never trusted.
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM],
                            options={"require": ["sub", "exp", "iat"]})
    except jwt.PyJWTError as exc:
        raise Unauthenticated("Your session is invalid or has expired.") from exc
    if not isinstance(claims.get("tv"), int):
        raise Unauthenticated("Your session is invalid or has expired.")
    return claims
