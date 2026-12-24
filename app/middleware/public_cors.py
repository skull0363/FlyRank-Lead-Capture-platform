import re

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response

from app.errors import error_response

PUBLIC_PATH = re.compile(r"^/v1/w/(?P<key>wk_[A-Za-z0-9_-]{10,64})/(?P<action>config|submissions)$")
ALLOWED_REQUEST_HEADERS = {"content-type", "idempotency-key"}


class PublicCORSMiddleware:
    """Per-widget CORS for the public routes. Admin routes get no CORS at all."""

    def __init__(self, app, policy):
        self.app = app
        self.policy = policy

    async def __call__(self, scope, receive, send):
        match = PUBLIC_PATH.match(scope.get("path", "")) if scope["type"] == "http" else None
        if not match:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        origin = headers.get("origin")
        decision = "no_origin"  # curl, servers: CORS doesn't apply to them
        if origin:
            # The policy may hit the database (sync), so run it in the thread pool.
            decision = await run_in_threadpool(self.policy.decide, match["key"], origin, match["action"])
        allowed = decision == "allowed"

        # 1. Preflight: answer it here; the app never sees it.
        if scope["method"] == "OPTIONS":
            requested = {
                h.strip().lower()
                for h in headers.get("access-control-request-headers", "").split(",")
                if h.strip()
            }
            ok = (
                allowed
                and match["action"] == "submissions"
                and headers.get("access-control-request-method") == "POST"
                and requested <= ALLOWED_REQUEST_HEADERS
            )
            if ok:
                response = Response(
                    status_code=204,
                    headers={
                        "Access-Control-Allow-Origin": origin,
                        "Access-Control-Allow-Methods": "POST",
                        "Access-Control-Allow-Headers": "Content-Type, Idempotency-Key",
                        "Access-Control-Max-Age": "600",
                        "Vary": "Origin",
                    },
                )
            else:
                response = Response(status_code=403, headers={"Vary": "Origin"})
            await response(scope, receive, send)
            return

        # 2. A browser on a site that isn't allowed: refuse before any work is done.
        #    A deleted or rotated key is a 404, exactly as it is for curl.
        if decision in ("unknown", "denied"):
            if decision == "unknown":
                response = error_response(
                    404, "widget_not_found", "Widget not found.", headers={"Vary": "Origin"}
                )
            else:
                response = error_response(
                    403,
                    "origin_not_allowed",
                    "This website is not allowed to use this widget.",
                    headers={"Vary": "Origin"},
                )
            await response(scope, receive, send)
            return

        # 3. Allowed (or no Origin at all): run the app and add CORS headers to
        #    whatever it returns, including 4xx and 429 responses.
        async def send_with_cors(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                h.append("Vary", "Origin")
                if allowed:
                    h["Access-Control-Allow-Origin"] = origin
                    h["Access-Control-Expose-Headers"] = "Idempotent-Replayed, X-Request-ID, Retry-After"
            await send(message)

        await self.app(scope, receive, send_with_cors)
