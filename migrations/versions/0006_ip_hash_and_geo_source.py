"""replace raw IPs with an HMAC; record which geo provider answered

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-22

Three steps: add the new column, fill it from the old one, drop the old one.
Autogenerate can only write the first and last; the middle is yours.
"""
from alembic import op
import sqlalchemy as sa

from app.config import get_settings
from app.services.privacy import hash_ip

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

submissions = sa.table("submissions", sa.column("id", sa.String),
                       sa.column("ip_address", sa.String), sa.column("ip_hash", sa.String))


def upgrade() -> None:
    with op.batch_alter_table("submissions") as batch:
        batch.add_column(sa.Column("ip_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("geo_source", sa.String(40), nullable=True))

    secret = get_settings().ip_hash_secret
    conn = op.get_bind()
    rows = conn.execute(sa.select(submissions.c.id, submissions.c.ip_address)
                        .where(submissions.c.ip_address.is_not(None))).all()
    for submission_id, ip in rows:
        conn.execute(submissions.update().where(submissions.c.id == submission_id)
                     .values(ip_hash=hash_ip(ip, secret)))

    with op.batch_alter_table("submissions") as batch:
        batch.drop_column("ip_address")


def downgrade() -> None:
    # The raw IPs are gone for good; that's the point. The column comes back empty.
    with op.batch_alter_table("submissions") as batch:
        batch.add_column(sa.Column("ip_address", sa.String(45), nullable=True))
        batch.drop_column("geo_source")
        batch.drop_column("ip_hash")
