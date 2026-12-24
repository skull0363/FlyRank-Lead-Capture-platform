# Alembic and SQLAlchemy only know about models that have been imported,
# so importing this package imports every model.
from app.models.base import Base
from app.models.job import Job
from app.models.submission import Submission
from app.models.tenant import Tenant
from app.models.widget import Widget

__all__ = ["Base", "Job", "Submission", "Tenant", "Widget"]
