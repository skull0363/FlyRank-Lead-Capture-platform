from slowapi import Limiter
from starlette.requests import Request

from app.config import get_settings


def client_ip(request: Request) -> str:
    # Behind a trusted proxy, uvicorn's --proxy-headers has already put the real
    # client IP here; it never trusts X-Forwarded-For from anyone else.
    return request.client.host if request.client else "unknown"


def widget_key(request: Request) -> str:
    return "widget:" + request.path_params.get("public_key", "")


# Limits are callables so they're read from settings when a request arrives.
limiter = Limiter(key_func=client_ip, storage_uri=get_settings().rate_limit_storage)
