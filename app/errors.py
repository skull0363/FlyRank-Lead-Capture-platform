from contextvars import ContextVar

from fastapi.responses import JSONResponse

# Set by RequestIdMiddleware for each request; read by error responses and log lines.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


class AppError(Exception):
    """A domain error. Services raise these; one handler turns them into HTTP responses."""

    status = 400
    code = "bad_request"
    message = "The request could not be processed."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: dict | None = None,
        headers: dict | None = None,
    ):
        self.message = message or self.message
        self.code = code or self.code
        self.details = details
        self.headers = headers
        super().__init__(self.message)


class NotFound(AppError):
    status, code, message = 404, "not_found", "Not found."


class ValidationFailed(AppError):
    status, code, message = 400, "validation_failed", "Some fields are invalid."


class Conflict(AppError):
    status, code, message = 409, "conflict", "This conflicts with existing data."


class PayloadTooLarge(AppError):
    status, code, message = 413, "payload_too_large", "The request body is too large."


class RateLimited(AppError):
    status, code, message = 429, "rate_limited", "Too many requests. Please try again later."


class Forbidden(AppError):
    status, code, message = 403, "forbidden", "You are not allowed to do this."


class Unauthenticated(AppError):
    status, code, message = 401, "not_authenticated", "Please log in."


def error_body(code: str, message: str, details: dict | None = None) -> dict:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error, "request_id": request_id_var.get()}


def error_response(
    status: int, code: str, message: str, details: dict | None = None, headers: dict | None = None
) -> JSONResponse:
    """The single error envelope, usable from routes, handlers and raw ASGI middleware."""
    all_headers = dict(headers or {})
    request_id = request_id_var.get()
    if request_id:
        all_headers["X-Request-ID"] = request_id
    return JSONResponse(error_body(code, message, details), status_code=status, headers=all_headers)
