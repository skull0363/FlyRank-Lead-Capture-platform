from starlette.datastructures import Headers

from app.errors import error_response

WRITE_METHODS = {"POST", "PUT", "PATCH"}


class BodySizeLimitMiddleware:
    """Reject oversized bodies from the headers alone, before a single byte is read."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in WRITE_METHODS:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        length = headers.get("content-length")

        if "transfer-encoding" in headers:
            # Chunked upload: the size isn't known in advance. Browsers never do this for fetch().
            response = error_response(411, "length_required", "Content-Length header is required.")
        elif length is not None and not length.isdigit():
            response = error_response(400, "invalid_content_length", "Content-Length must be a number.")
        elif length is not None and int(length) > self.max_bytes:
            response = error_response(413, "payload_too_large",
                                      f"Request body must be at most {self.max_bytes} bytes.")
        else:
            # No Content-Length and no Transfer-Encoding means an empty body (HTTP/1.1 rules).
            await self.app(scope, receive, send)
            return

        await response(scope, receive, send)
