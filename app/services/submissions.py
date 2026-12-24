import hashlib
import json
from dataclasses import dataclass

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import Submission, Widget
from app.repositories import jobs as job_repo
from app.repositories import submissions as submission_repo
from app.repositories import widgets as widget_repo
from app.schemas.submissions import SubmissionIn
from app.services.geo import GeoChain
from app.services.origins import normalize_origin, origin_allowed
from app.services.privacy import hash_ip
from app.services.spam import spam_reason

MAX_LENGTH = {"text": 500, "email": 320, "textarea": 5_000}

# per-field problem -> top-level error code when it's the only kind of problem
PROBLEM_CODES = {
    "unknown_field": "unknown_fields",
    "required": "missing_required_fields",
    "too_long": "field_too_long",
    "invalid_email": "invalid_email",
}


@dataclass(frozen=True)
class SubmitResult:
    id: str
    replayed: bool


def validate_against_widget(fields: list[dict], data: dict[str, str]) -> dict[str, str]:
    """Check a submission against the widget's own field list and return a cleaned copy."""
    specs = {f["name"]: f for f in fields}
    problems = {name: "unknown_field" for name in sorted(set(data) - set(specs))}
    cleaned: dict[str, str] = {}
    for name, spec in specs.items():
        value = data.get(name, "").strip()
        if not value:
            if spec.get("required"):
                problems[name] = "required"
            continue
        if len(value) > MAX_LENGTH[spec["type"]]:
            problems[name] = "too_long"
            continue
        if spec["type"] == "email":
            try:
                # No DNS lookups: that would be a network call driven by attacker input.
                value = validate_email(value, check_deliverability=False).normalized
            except EmailNotValidError:
                problems[name] = "invalid_email"
                continue
        cleaned[name] = value
    if problems:
        kinds = set(problems.values())
        code = PROBLEM_CODES[kinds.pop()] if len(kinds) == 1 else "validation_failed"
        raise ValidationFailed("Some fields need attention.", code=code, details={"fields": problems})
    return cleaned


def payload_fingerprint(cleaned: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(cleaned, sort_keys=True).encode("utf-8")).hexdigest()


def first_email(fields: list[dict], cleaned: dict[str, str]) -> str | None:
    for spec in fields:
        if spec["type"] == "email" and cleaned.get(spec["name"]):
            return cleaned[spec["name"]]
    return None


class SubmissionService:
    def __init__(self, session: Session, geo: GeoChain, settings):
        self.session = session
        self.geo = geo
        self.settings = settings

    def _check_origin(self, widget: Widget, origin: str | None) -> str | None:
        """Defence in depth: the CORS middleware already checked this for browsers."""
        if origin is None:
            if self.settings.require_origin_on_submit:
                raise Forbidden("An Origin header is required.", code="origin_required")
            return None
        if not origin_allowed(origin, widget.allowed_origins):
            raise Forbidden("This website is not allowed to use this widget.", code="origin_not_allowed")
        return normalize_origin(origin)

    def _replay(self, existing: Submission, fingerprint: str) -> SubmitResult:
        if existing.payload_hash and existing.payload_hash != fingerprint:
            raise Conflict(
                "This Idempotency-Key was already used for different data.", code="idempotency_key_reused"
            )
        return SubmitResult(id=existing.id, replayed=True)

    def submit(
        self,
        public_key: str,
        raw: SubmissionIn,
        client_ip: str | None,
        idempotency_key: str | None,
        origin: str | None,
    ) -> SubmitResult:
        widget = widget_repo.get_public(self.session, public_key)
        if widget is None:
            raise NotFound("Widget not found.", code="widget_not_found")
        stored_origin = self._check_origin(widget, origin)
        cleaned = validate_against_widget(widget.fields, raw.data)
        fingerprint = payload_fingerprint(cleaned)

        if idempotency_key:  # fast path for the common retry; the unique constraint is the guarantee
            existing = submission_repo.find_by_idempotency_key(self.session, widget.id, idempotency_key)
            if existing:
                return self._replay(existing, fingerprint)

        reason = spam_reason(raw.hp, raw.elapsed_ms)
        geo = None if reason else self.geo.enrich(client_ip)  # spam gets no enrichment
        submission = Submission(
            tenant_id=widget.tenant_id,
            widget_id=widget.id,
            data=cleaned,
            idempotency_key=idempotency_key,
            payload_hash=fingerprint,
            ip_hash=hash_ip(client_ip, self.settings.ip_hash_secret) if client_ip else None,
            country=geo.country if geo else None,
            city=geo.city if geo else None,
            geo_source=geo.source if geo else None,
            is_spam=reason is not None,
            spam_reason=reason,
            origin=stored_origin,
        )
        try:
            submission_repo.add(self.session, submission)
            if reason is None and first_email(widget.fields, cleaned):
                # Same transaction as the submission: both are stored, or neither is.
                job_repo.enqueue(
                    self.session,
                    "send_confirmation",
                    {"submission_id": submission.id},
                    tenant_id=widget.tenant_id,
                )
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            if not idempotency_key:
                raise  # not a duplicate key: let the 500 handler log it
            existing = submission_repo.find_by_idempotency_key(self.session, widget.id, idempotency_key)
            if existing is None:
                raise
            return self._replay(existing, fingerprint)
        return SubmitResult(id=submission.id, replayed=False)
