from sqlalchemy import JSON, Column, ForeignKey, Integer, String, Text

from app.clock import utcnow
from app.models.base import Base, UTCDateTime, new_id


class Widget(Base):
    __tablename__ = "widgets"

    id = Column(String(36), primary_key=True, default=new_id)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    type = Column(String(20), nullable=False)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    fields = Column(JSON, nullable=False)
    button_text = Column(String(60), nullable=False)
    display_options = Column(JSON, nullable=False)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(UTCDateTime, nullable=False, default=utcnow)
    updated_at = Column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at = Column(UTCDateTime, nullable=True)  # Part 1.4
    public_key = Column(String(64), nullable=False, unique=True)  # Part 5
    allowed_origins = Column(JSON, nullable=False, default=list)  # Part 5

