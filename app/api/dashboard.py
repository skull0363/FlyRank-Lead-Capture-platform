from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.api.deps import get_current_tenant, get_dashboard_service
from app.clock import utcnow
from app.models import Tenant
from app.schemas.dashboard import StatsOut, SubmissionPage
from app.services.dashboard import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/submissions", response_model=SubmissionPage)
def submissions(limit: int = Query(50, ge=1, le=100), cursor: str | None = None,
                widget_id: str | None = None, include_spam: bool = False,
                tenant: Tenant = Depends(get_current_tenant),
                service: DashboardService = Depends(get_dashboard_service)):
    return service.submissions_page(tenant.id, limit=limit, cursor=cursor,
                                    widget_id=widget_id, include_spam=include_spam)


@router.get("/stats", response_model=StatsOut)
def stats(days: int = Query(30, ge=1, le=365), tenant: Tenant = Depends(get_current_tenant),
          service: DashboardService = Depends(get_dashboard_service)):
    return service.stats(tenant.id, days, utcnow())


@router.get("/submissions.csv")
def export_csv(widget_id: str | None = None, include_spam: bool = False,
               tenant: Tenant = Depends(get_current_tenant),
               service: DashboardService = Depends(get_dashboard_service)):
    return StreamingResponse(
        service.export_csv(tenant.id, widget_id, include_spam),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="leads.csv"'},
    )
