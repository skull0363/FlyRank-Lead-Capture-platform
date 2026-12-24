from sqlalchemy import Column, String

from app.clock import utcnow
from app.models.base import Base, UTCDateTime, new_id


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(String(36), primary_key=True, default=new_id)
    name = Column(String(120), nullable=False)
    email = Column(String(320), nullable=False, unique=True)
    password_hash = Column(String(100), nullable=False)
    created_at = Column(UTCDateTime, nullable=False, default=utcnow)

