import threading
import time
from urllib.parse import urlsplit

DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_origin(value: str, *, allow_wildcard: bool = False) -> str:
    """Turn 'https://Shop.com:443/' into 'https://shop.com'. Raise ValueError if it isn't an origin."""
    parts = urlsplit(value.strip())
    if parts.scheme not in DEFAULT_PORTS or not parts.hostname:
        raise ValueError("Use a full origin like https://example.com")
    if parts.path not in ("", "/") or parts.query or parts.fragment or parts.username:
        raise ValueError("An origin has no path, query or credentials")
    host = parts.hostname  # urlsplit already lowercases it
    if "*" in host:
        if not allow_wildcard or not host.startswith("*.") or "*" in host[2:]:
            raise ValueError("Wildcards are only allowed as the first label, like https://*.example.com")
    origin = f"{parts.scheme}://{host}"
    if parts.port and parts.port != DEFAULT_PORTS[parts.scheme]:  # .port raises ValueError if invalid
        origin += f":{parts.port}"
    return origin


def origin_allowed(origin: str | None, allowed: list[str]) -> bool:
    if not origin:
        return False
    try:
        origin = normalize_origin(origin)  # wildcards rejected for real origins
    except ValueError:
        return False  # includes the literal "null"
    scheme, _, rest = origin.partition("://")
    for pattern in allowed:
        if pattern == origin:
            return True
        p_scheme, _, p_rest = pattern.partition("://")
        if p_scheme == scheme and p_rest.startswith("*."):
            suffix = p_rest[1:]  # ".example.com" (with port if any)
            if rest.endswith(suffix) and len(rest) > len(suffix):
                return True
    return False


class OriginPolicy:
    """Answers 'may this origin use this widget?' with a short in-memory cache.

    The cache is per process: with several server processes, a change can take up
    to `ttl_seconds` to reach the others. That's a documented limitation.
    """

    def __init__(self, session_factory, platform_origin: str, ttl_seconds: float = 60.0):
        self.session_factory = session_factory
        self.platform_origin = normalize_origin(platform_origin)
        self.ttl = ttl_seconds
        self._cache: dict[str, tuple[float, list[str] | None]] = {}
        self._lock = threading.Lock()

    def _allowed_for(self, public_key: str) -> list[str] | None:
        now = time.monotonic()
        with self._lock:
            hit = self._cache.get(public_key)
            if hit and hit[0] > now:
                return hit[1]
        from app.repositories import widgets as widget_repo  # avoids an import cycle

        with self.session_factory() as session:
            widget = widget_repo.get_public(session, public_key)
            allowed = list(widget.allowed_origins) if widget else None  # None = unknown/deleted
        with self._lock:
            self._cache[public_key] = (now + self.ttl, allowed)
        return allowed

    def decide(self, public_key: str, origin: str, action: str) -> str:
        """Returns "unknown" (no such live widget), "allowed" or "denied"."""
        allowed = self._allowed_for(public_key)
        if allowed is None:
            return "unknown"
        if action == "config" and origin_allowed(origin, [self.platform_origin]):
            return "allowed"  # the dashboard's live preview may read config, never submit
        return "allowed" if origin_allowed(origin, allowed) else "denied"

    def is_allowed(self, public_key: str, origin: str, action: str) -> bool:
        return self.decide(public_key, origin, action) == "allowed"

    def invalidate(self, public_key: str) -> None:
        with self._lock:
            self._cache.pop(public_key, None)
