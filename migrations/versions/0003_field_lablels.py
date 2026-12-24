"""give every stored widget field a label

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22

A data migration: the column type doesn't change (fields is JSON), but every
existing field definition needs the new required "label" key.
"""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

widgets = sa.table("widgets", sa.column("id", sa.String), sa.column("fields", sa.JSON))


def _rewrite(transform) -> None:
    conn = op.get_bind()
    for widget_id, fields in conn.execute(sa.select(widgets.c.id, widgets.c.fields)).all():
        conn.execute(
            widgets.update()
            .where(widgets.c.id == widget_id)
            .values(fields=[transform(dict(f)) for f in fields])
        )


def upgrade() -> None:
    def add_label(field: dict) -> dict:
        field.setdefault("label", field["name"].replace("_", " ").capitalize()[:80])
        return field

    _rewrite(add_label)


def downgrade() -> None:
    def drop_label(field: dict) -> dict:
        field.pop("label", None)
        return field

    _rewrite(drop_label)
