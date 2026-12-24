import base64
import binascii
import csv
import io
from collections.abc import Iterator
from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ValidationFailed
from app.models import Submission, Widget
from app.repositories import jobs as job_repo
from app.repositories import submissions as submission_repo
from app.schemas.dashboard import (
    CountryCount,
    DailyCount,
    StatsOut,
    SubmissionOut,
    SubmissionPage,
    WidgetCount,
)

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
EXPORT_BATCH = 500


def encode_cursor(created_at: datetime, submission_id: str) -> str:
    raw = f"{created_at.isoformat()}|{submission_id}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        created, _, submission_id = raw.partition("|")
        created_at = datetime.fromisoformat(created)
        if created_at.tzinfo is None or not submission_id:
            raise ValueError
    except (ValueError, UnicodeError, binascii.Error):
        raise ValidationFailed("The cursor is not valid.", code="invalid_cursor") from None
    return created_at, submission_id


def safe_cell(value) -> str:
    """Stop spreadsheets from running a cell as a formula (CSV injection)."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def to_out(submission: Submission, widget: Widget) -> SubmissionOut:
    return SubmissionOut(
        id=submission.id,
        widget_id=widget.id,
        widget_title=widget.title,
        widget_deleted=widget.deleted_at is not None,
        data=submission.data,
        country=submission.country,
        city=submission.city,
        geo_source=submission.geo_source,
        origin=submission.origin,
        is_spam=submission.is_spam,
        spam_reason=submission.spam_reason,
        created_at=submission.created_at,
    )


class DashboardService:
    def __init__(self, session: Session):
        self.session = session

    def submissions_page(
        self, tenant_id: str, *, limit: int, cursor: str | None, widget_id: str | None, include_spam: bool
    ) -> SubmissionPage:
        after = decode_cursor(cursor) if cursor else None
        rows = submission_repo.page_for_tenant(
            self.session,
            tenant_id,
            limit=limit + 1,
            after=after,
            widget_id=widget_id,
            include_spam=include_spam,
        )
        has_more = len(rows) > limit  # we fetched one extra row to find out
        rows = rows[:limit]
        next_cursor = encode_cursor(rows[-1][0].created_at, rows[-1][0].id) if has_more else None
        return SubmissionPage(items=[to_out(s, w) for s, w in rows], next_cursor=next_cursor)

    def stats(self, tenant_id: str, days: int, now: datetime) -> StatsOut:
        first_day = now.date() - timedelta(days=days - 1)
        since = datetime.combine(first_day, time.min, tzinfo=now.tzinfo)  # UTC midnight
        per_day = submission_repo.daily_counts(self.session, tenant_id, since)
        return StatsOut(
            days=days,
            leads=submission_repo.count_in_window(self.session, tenant_id, since, spam=False),
            spam_blocked=submission_repo.count_in_window(self.session, tenant_id, since, spam=True),
            failed_notifications=job_repo.count_dead_for_tenant(self.session, tenant_id),
            # Every day in the window, including days with no leads (GROUP BY skips those).
            daily=[
                DailyCount(
                    date=first_day + timedelta(days=i), leads=per_day.get(first_day + timedelta(days=i), 0)
                )
                for i in range(days)
            ],
            by_widget=[
                WidgetCount(widget_id=w, title=t, leads=n)
                for w, t, n in submission_repo.by_widget(self.session, tenant_id, since)
            ],
            by_country=[
                CountryCount(country=c or "Unknown", leads=n)
                for c, n in submission_repo.by_country(self.session, tenant_id, since)
            ],
        )

    def export_csv(self, tenant_id: str, widget_id: str | None, include_spam: bool) -> Iterator[str]:
        widgets_query = select(Widget).where(Widget.tenant_id == tenant_id).order_by(Widget.created_at)
        if widget_id:
            widgets_query = widgets_query.where(Widget.id == widget_id)
        field_names: list[str] = []
        for widget in self.session.execute(widgets_query).scalars():
            for spec in widget.fields:
                if spec["name"] not in field_names:
                    field_names.append(spec["name"])

        buffer = io.StringIO()
        writer = csv.writer(buffer)

        def flush() -> str:
            text = buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()
            return text

        writer.writerow(["created_at", "widget", *field_names, "country", "city", "origin"])
        yield flush()
        after = None
        while True:
            rows = submission_repo.page_for_tenant(
                self.session,
                tenant_id,
                limit=EXPORT_BATCH,
                after=after,
                widget_id=widget_id,
                include_spam=include_spam,
            )
            for s, w in rows:
                writer.writerow(
                    [
                        safe_cell(v)
                        for v in (
                            s.created_at.isoformat(),
                            w.title,
                            *(s.data.get(n, "") for n in field_names),
                            s.country,
                            s.city,
                            s.origin,
                        )
                    ]
                )
            if rows:
                yield flush()
            if len(rows) < EXPORT_BATCH:
                return
            after = (rows[-1][0].created_at, rows[-1][0].id)
