"""record why a submission was marked as spam

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-22
"""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("submissions") as batch:
        batch.add_column(sa.Column("spam_reason", sa.String(40), nullable=True))
    # Before this change the honeypot was the only spam check, so that's the reason for old rows.
    op.execute("UPDATE submissions SET spam_reason = 'honeypot' WHERE is_spam")


def downgrade() -> None:
    with op.batch_alter_table("submissions") as batch:
        batch.drop_column("spam_reason")
