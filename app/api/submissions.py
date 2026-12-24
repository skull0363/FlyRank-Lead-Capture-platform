import re

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.deps import get_submission_service
from app.config import get_settings
from app.errors import ValidationFailed
from app.limiter import client_ip, limiter, widget_key
from app.schemas.submissions import SubmissionCreated, SubmissionIn
from app.services.submissions import SubmissionService

router = APIRouter(tags=["public"])

IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


# Plain `def`, not `async def`: the service does blocking database and HTTP calls,
# so FastAPI must run it in the thread pool instead of on the event loop.
@router.post("/v1/w/{public_key}/submissions", response_model=SubmissionCreated,
             status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().submit_limit_per_ip)
@limiter.limit(lambda: get_settings().submit_limit_per_widget, key_func=widget_key)
def submit(public_key: str, request: Request, response: Response, body: SubmissionIn,
           idempotency_key: str | None = Header(default=None),
           service: SubmissionService = Depends(get_submission_service)):
    if idempotency_key is not None and not IDEMPOTENCY_KEY.match(idempotency_key):
        raise ValidationFailed("Idempotency-Key must be 1-100 letters, digits, '-' or '_'.",
                               code="invalid_idempotency_key")
    result = service.submit(public_key, body, client_ip(request), idempotency_key,
                            request.headers.get("origin"))
    if result.replayed:
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replayed"] = "true"
    return SubmissionCreated(id=result.id)
