from sqlalchemy import JSON, Boolean, Column, ForeignKey, Index, String, UniqueConstraint

from app.clock import utcnow
from app.models.base import Base, UTCDateTime, new_id


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("widget_id", "idempotency_key", name="uq_submissions_widget_idempotency"),
        Index("ix_submissions_tenant_created", "tenant_id", "created_at"),
        Index("ix_submissions_widget_created", "widget_id", "created_at"),
    )

    id = Column(String(36), primary_key=True, default=new_id)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False)
    widget_id = Column(String(36), ForeignKey("widgets.id"), nullable=False)
    data = Column(JSON, nullable=False)
    idempotency_key = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    is_spam = Column(Boolean, nullable=False, default=False)
    created_at = Column(UTCDateTime, nullable=False, default=utcnow)
    payload_hash = Column(String(64), nullable=True) 
    confirmation_sent_at = Column(UTCDateTime, nullable=True)  
    ip_hash = Column(String(64), nullable=True) 
    geo_source = Column(String(40), nullable=True) 
    spam_reason = Column(String(40), nullable=True)  # Part 4.4
    origin = Column(String(255), nullable=True)  # Part 5





