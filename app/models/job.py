from sqlalchemy import JSON, Column, Index, Integer, String, Text

from app.clock import utcnow
from app.models.base import Base, UTCDateTime, new_id


class Job(Base):
    """One unit of background work, written in the same transaction as the data it's about."""

    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status_run_after", "status", "run_after"),)

    id = Column(String(36), primary_key=True, default=new_id)
    tenant_id = Column(String(36), nullable=True, index=True)
    kind = Column(String(50), nullable=False)
    payload = Column(JSON, nullable=False)
    status = Column(String(20), nullable=False, default="pending")  # pending|running|succeeded|dead
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    run_after = Column(UTCDateTime, nullable=False, default=utcnow)
    locked_at = Column(UTCDateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(UTCDateTime, nullable=False, default=utcnow)
    updated_at = Column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
