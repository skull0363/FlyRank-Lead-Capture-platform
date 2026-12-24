import hashlib
import hmac


def hash_ip(ip: str, secret: str) -> str:
    """HMAC-SHA256 of an IP. Same IP -> same value, but irreversible without the secret."""
    return hmac.new(secret.encode("utf-8"), ip.encode("utf-8"), hashlib.sha256).hexdigest()
