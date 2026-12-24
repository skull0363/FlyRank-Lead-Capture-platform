from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Tenant


def get(session: Session, tenant_id: str) -> Tenant | None:
    return session.get(Tenant, tenant_id)


def get_by_email(session: Session, email: str) -> Tenant | None:
    return session.execute(select(Tenant).where(Tenant.email == email)).scalar_one_or_none()


def add(session: Session, tenant: Tenant) -> Tenant:
    session.add(tenant)
    session.flush()
    return tenant
