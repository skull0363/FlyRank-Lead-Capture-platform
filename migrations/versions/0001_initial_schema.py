"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-22
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "widgets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("button_text", sa.String(60), nullable=False),
        sa.Column("display_options", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_widgets_tenant_id", "widgets", ["tenant_id"])
    op.create_table(
        "submissions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("widget_id", sa.String(36), sa.ForeignKey("widgets.id"), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("is_spam", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("widget_id", "idempotency_key", name="uq_submissions_widget_idempotency"),
    )
    # (tenant_id, created_at) serves "this tenant's leads, newest first" in one index walk.
    op.create_index("ix_submissions_tenant_created", "submissions", ["tenant_id", "created_at"])
    op.create_index("ix_submissions_widget_created", "submissions", ["widget_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_submissions_widget_created", table_name="submissions")
    op.drop_index("ix_submissions_tenant_created", table_name="submissions")
    op.drop_table("submissions")
    op.drop_index("ix_widgets_tenant_id", table_name="widgets")
    op.drop_table("widgets")
    op.drop_table("tenants")
