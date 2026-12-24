from datetime import date, datetime

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.models import Submission, Widget


def add(session: Session, submission: Submission) -> Submission:
    session.add(submission)
    session.flush()  # assigns defaults and surfaces constraint errors now
    return submission


def find_by_idempotency_key(session: Session, widget_id: str, key: str) -> Submission | None:
    return session.execute(
        select(Submission).where(Submission.widget_id == widget_id, Submission.idempotency_key == key)
    ).scalar_one_or_none()


def page_for_tenant(
    session: Session,
    tenant_id: str,
    *,
    limit: int,
    after: tuple[datetime, str] | None = None,
    widget_id: str | None = None,
    include_spam: bool = False,
) -> list[tuple[Submission, Widget]]:
    """Newest first, keyset-paginated. Returns up to `limit` (submission, widget) pairs."""
    query = (
        select(Submission, Widget)
        .join(Widget, Widget.id == Submission.widget_id)
        .where(Submission.tenant_id == tenant_id)
        .order_by(Submission.created_at.desc(), Submission.id.desc())
        .limit(limit)
    )
    if widget_id:
        query = query.where(Submission.widget_id == widget_id)
    if not include_spam:
        query = query.where(Submission.is_spam.is_(False))
    if after:
        query = query.where(tuple_(Submission.created_at, Submission.id) < after)
    return [(s, w) for s, w in session.execute(query)]


def count_in_window(session: Session, tenant_id: str, since: datetime, *, spam: bool) -> int:
    return session.execute(
        select(func.count())
        .select_from(Submission)
        .where(
            Submission.tenant_id == tenant_id, Submission.created_at >= since, Submission.is_spam.is_(spam)
        )
    ).scalar_one()


def daily_counts(session: Session, tenant_id: str, since: datetime) -> dict[date, int]:
    day = func.date(Submission.created_at)
    rows = session.execute(
        select(day, func.count())
        .where(
            Submission.tenant_id == tenant_id, Submission.created_at >= since, Submission.is_spam.is_(False)
        )
        .group_by(day)
    )
    # Postgres returns date objects, SQLite returns 'YYYY-MM-DD' strings.
    return {(d if isinstance(d, date) else date.fromisoformat(d)): n for d, n in rows}


def by_widget(session: Session, tenant_id: str, since: datetime) -> list[tuple[str, str, int]]:
    rows = session.execute(
        select(Widget.id, Widget.title, func.count(Submission.id))
        .join(Submission, Submission.widget_id == Widget.id)
        .where(
            Submission.tenant_id == tenant_id, Submission.created_at >= since, Submission.is_spam.is_(False)
        )
        .group_by(Widget.id, Widget.title)
        .order_by(func.count(Submission.id).desc())
    )
    return [tuple(r) for r in rows]


def by_country(session: Session, tenant_id: str, since: datetime) -> list[tuple[str | None, int]]:
    rows = session.execute(
        select(Submission.country, func.count())
        .where(
            Submission.tenant_id == tenant_id, Submission.created_at >= since, Submission.is_spam.is_(False)
        )
        .group_by(Submission.country)
        .order_by(func.count().desc())
    )
    return [tuple(r) for r in rows]
