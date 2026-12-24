import secrets

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.errors import NotFound
from app.models import Widget
from app.repositories import widgets as widget_repo
from app.schemas.widgets import WidgetIn, WidgetOut
from app.services.bundle import embed_snippet


def new_public_key() -> str:
    return "wk_" + secrets.token_urlsafe(18)  # 18 random bytes = 144 bits


class WidgetService:
    def __init__(self, session: Session, settings, origin_policy=None):
        self.session = session
        self.settings = settings
        self.origin_policy = origin_policy

    def _owned(self, tenant_id: str, widget_id: str) -> Widget:
        widget = widget_repo.get_owned(self.session, tenant_id, widget_id)
        if widget is None:  # someone else's widget looks exactly like a missing one
            raise NotFound("Widget not found.", code="widget_not_found")
        return widget

    def _apply(self, widget: Widget, data: WidgetIn) -> None:
        # Explicit assignments, never Widget(**data): a client can't set tenant_id or version.
        widget.type = data.type
        widget.title = data.title.strip()
        widget.description = data.description
        widget.fields = [f.model_dump() for f in data.fields]
        widget.button_text = data.button_text
        widget.display_options = data.display_options.model_dump()
        widget.allowed_origins = data.allowed_origins

    def _invalidate(self, public_key: str) -> None:
        if self.origin_policy is not None:
            self.origin_policy.invalidate(public_key)

    def to_out(self, widget: Widget, leads: int = 0) -> WidgetOut:
        return WidgetOut.model_validate(
            {
                **{
                    c: getattr(widget, c)
                    for c in (
                        "id",
                        "type",
                        "title",
                        "description",
                        "fields",
                        "button_text",
                        "display_options",
                        "allowed_origins",
                        "public_key",
                        "version",
                        "created_at",
                        "updated_at",
                    )
                },
                "snippet": embed_snippet(self.settings.public_base_url, widget.public_key),
                "leads": leads,
            }
        )

    def create(self, tenant_id: str, data: WidgetIn) -> Widget:
        widget = Widget(tenant_id=tenant_id, public_key=new_public_key(), version=1)
        self._apply(widget, data)
        widget_repo.add(self.session, widget)
        self.session.commit()
        return widget

    def list_with_leads(self, tenant_id: str) -> list[tuple[Widget, int]]:
        counts = widget_repo.lead_counts(self.session, tenant_id)
        return [(w, counts.get(w.id, 0)) for w in widget_repo.list_owned(self.session, tenant_id)]

    def get(self, tenant_id: str, widget_id: str) -> Widget:
        return self._owned(tenant_id, widget_id)

    def update(self, tenant_id: str, widget_id: str, data: WidgetIn) -> Widget:
        widget = self._owned(tenant_id, widget_id)
        self._apply(widget, data)
        widget.version += 1  # changes the config ETag, so browsers fetch the new version
        self.session.commit()
        self._invalidate(widget.public_key)
        return widget

    def delete(self, tenant_id: str, widget_id: str) -> None:
        widget = self._owned(tenant_id, widget_id)
        widget.deleted_at = utcnow()  # soft delete: the leads stay
        self.session.commit()
        self._invalidate(widget.public_key)

    def rotate_key(self, tenant_id: str, widget_id: str) -> Widget:
        widget = self._owned(tenant_id, widget_id)
        old_key = widget.public_key
        widget.public_key = new_public_key()
        widget.version += 1
        self.session.commit()
        self._invalidate(old_key)
        return widget
