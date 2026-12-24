import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import auth, dashboard, delivery, health, submissions, widgets
from app.config import get_settings
from app.db import get_sessionmaker
from app.errors import AppError, error_response
from app.limiter import limiter
from app.logging_setup import configure_logging
from app.middleware.body_limit import BodySizeLimitMiddleware
from app.middleware.public_cors import PublicCORSMiddleware
from app.middleware.request_id import RequestIdMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.services.bundle import WidgetBundle
from app.services.geo import build_geo_chain
from app.services.origins import OriginPolicy

log = logging.getLogger("app")

DASHBOARD_DIR = Path(__file__).resolve().parent / "static" / "dashboard"
HTTP_CODES = {404: "not_found", 405: "method_not_allowed"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    # One shared HTTP client for geo lookups: reuses connections instead of a new TLS handshake each time.
    with httpx.Client() as http:
        app.state.geo_chain = build_geo_chain(http, settings)
        yield


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return error_response(exc.status, exc.code, exc.message, exc.details, exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return error_response(
            exc.status_code,
            HTTP_CODES.get(exc.status_code, "http_error"),
            message,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError):
        fields = {".".join(str(p) for p in e["loc"][1:]) or e["loc"][0]: e["msg"] for e in exc.errors()}
        return error_response(422, "invalid_request", "The request is malformed.", {"fields": fields})

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(_: Request, exc: RateLimitExceeded):
        retry_after = str(exc.limit.limit.get_expiry())
        return error_response(
            429,
            "rate_limited",
            "Too many requests. Please try again later.",
            headers={"Retry-After": retry_after},
        )

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        # Full details go to the log (with the request ID); the client gets nothing internal.
        log.exception("unhandled error", exc_info=exc)
        return error_response(500, "internal_error", "Something went wrong on our side.")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    app = FastAPI(title="Lead Capture Platform", version="2.0.0", lifespan=lifespan)
    app.state.limiter = limiter
    app.state.bundle = WidgetBundle.load()
    app.state.origin_policy = OriginPolicy(get_sessionmaker(), settings.public_base_url)

    register_error_handlers(app)

    for router in (
        health.router,
        auth.router,
        widgets.router,
        delivery.router,
        submissions.router,
        dashboard.router,
    ):
        app.include_router(router)

    # Part 10: the dashboard is served from the API's own origin, so it needs no CORS.
    app.mount("/app", StaticFiles(directory=DASHBOARD_DIR, html=True, check_dir=False), name="dashboard")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/app/")

    # Middleware added LAST runs FIRST. Request order: RequestId -> PublicCORS -> BodyLimit
    # -> SecurityHeaders -> app. So CORS headers are added even to 413 responses.
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(PublicCORSMiddleware, policy=app.state.origin_policy)
    app.add_middleware(RequestIdMiddleware)
    return app


app = create_app()
