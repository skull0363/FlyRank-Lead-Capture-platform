"""public widget keys, per-widget allowed origins, submission origin

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-22

Adding a NOT NULL column to a table that may have rows: add it nullable,
give every existing row a value, then make it NOT NULL.
"""

import secrets

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

widgets = sa.table("widgets", sa.column("id", sa.String), sa.column("public_key", sa.String))


def upgrade() -> None:
    with op.batch_alter_table("widgets") as batch:
        batch.add_column(sa.Column("public_key", sa.String(64), nullable=True))
        # Existing widgets start with no allowed origins: closed until the owner adds a domain.
        batch.add_column(sa.Column("allowed_origins", sa.JSON(), nullable=False, server_default="[]"))

    conn = op.get_bind()
    for (widget_id,) in conn.execute(sa.select(widgets.c.id)).all():
        conn.execute(
            widgets.update()
            .where(widgets.c.id == widget_id)
            .values(public_key="wk_" + secrets.token_urlsafe(18))
        )

    with op.batch_alter_table("widgets") as batch:
        batch.alter_column("public_key", existing_type=sa.String(64), nullable=False)
        batch.create_unique_constraint("uq_widgets_public_key", ["public_key"])

    with op.batch_alter_table("submissions") as batch:
        batch.add_column(sa.Column("origin", sa.String(255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("submissions") as batch:
        batch.drop_column("origin")
    with op.batch_alter_table("widgets") as batch:
        batch.drop_constraint("uq_widgets_public_key", type_="unique")
        batch.drop_column("allowed_origins")
        batch.drop_column("public_key")
