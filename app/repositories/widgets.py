"""Every widget query lives here, so the tenant and soft-delete rules are written once."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Submission, Widget


def get_owned(session: Session, tenant_id: str, widget_id: str) -> Widget | None:
    return session.execute(
        select(Widget).where(
            Widget.id == widget_id, Widget.tenant_id == tenant_id, Widget.deleted_at.is_(None)
        )
    ).scalar_one_or_none()


def list_owned(session: Session, tenant_id: str) -> list[Widget]:
    return list(
        session.execute(
            select(Widget)
            .where(Widget.tenant_id == tenant_id, Widget.deleted_at.is_(None))
            .order_by(Widget.created_at.desc(), Widget.id.desc())
        ).scalars()
    )


def get_public(session: Session, public_key: str) -> Widget | None:
    """The widget behind a public key, for anyone (no tenant), never a deleted one."""
    return session.execute(
        select(Widget).where(Widget.public_key == public_key, Widget.deleted_at.is_(None))
    ).scalar_one_or_none()


def lead_counts(session: Session, tenant_id: str) -> dict[str, int]:
    rows = session.execute(
        select(Submission.widget_id, func.count())
        .where(Submission.tenant_id == tenant_id, Submission.is_spam.is_(False))
        .group_by(Submission.widget_id)
    )
    return {widget_id: count for widget_id, count in rows}


def add(session: Session, widget: Widget) -> Widget:
    session.add(widget)
    session.flush()
    return widget
