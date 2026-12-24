from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.errors import Forbidden, Unauthenticated
from app.models import Tenant
from app.services.auth import AuthService
from app.services.dashboard import DashboardService
from app.services.geo import GeoChain
from app.services.submissions import SubmissionService
from app.services.widgets import WidgetService

SESSION_COOKIE = "session"
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "dashboard"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_auth_service(db: Session = Depends(get_db),
                     settings: Settings = Depends(get_settings)) -> AuthService:
    return AuthService(db, settings)


def get_current_tenant(request: Request, auth: AuthService = Depends(get_auth_service)) -> Tenant:
    """Accepts a Bearer token (curl, scripts, tests) or the dashboard's session cookie."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        # No CSRF check: browsers never attach Authorization headers on their own.
        return auth.authenticate(header[7:].strip())

    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise Unauthenticated()
    tenant = auth.authenticate(token)
    # Part 10.2: a cookie is sent automatically, so state changes need proof
    # that the request came from our own page (other sites can't set this header).
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise Forbidden("This request is missing its CSRF header.", code="csrf_check_failed")
    return tenant


def get_geo_chain(request: Request) -> GeoChain:
    return request.app.state.geo_chain


def get_widget_service(request: Request, db: Session = Depends(get_db),
                       settings: Settings = Depends(get_settings)) -> WidgetService:
    return WidgetService(db, settings, request.app.state.origin_policy)


def get_submission_service(db: Session = Depends(get_db), geo: GeoChain = Depends(get_geo_chain),
                           settings: Settings = Depends(get_settings)) -> SubmissionService:
    return SubmissionService(db, geo, settings)


def get_dashboard_service(db: Session = Depends(get_db)) -> DashboardService:
    return DashboardService(db)
