from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_tenant, get_widget_service
from app.models import Tenant
from app.schemas.widgets import WidgetIn, WidgetOut
from app.services.widgets import WidgetService

router = APIRouter(prefix="/widgets", tags=["widgets"])


@router.post("", response_model=WidgetOut, status_code=status.HTTP_201_CREATED)
def create_widget(body: WidgetIn, tenant: Tenant = Depends(get_current_tenant),
                  service: WidgetService = Depends(get_widget_service)):
    return service.to_out(service.create(tenant.id, body))


@router.get("", response_model=list[WidgetOut])
def list_widgets(tenant: Tenant = Depends(get_current_tenant),
                 service: WidgetService = Depends(get_widget_service)):
    return [service.to_out(w, leads) for w, leads in service.list_with_leads(tenant.id)]


@router.get("/{widget_id}", response_model=WidgetOut)
def get_widget(widget_id: str, tenant: Tenant = Depends(get_current_tenant),
               service: WidgetService = Depends(get_widget_service)):
    return service.to_out(service.get(tenant.id, widget_id))


@router.put("/{widget_id}", response_model=WidgetOut)
def update_widget(widget_id: str, body: WidgetIn, tenant: Tenant = Depends(get_current_tenant),
                  service: WidgetService = Depends(get_widget_service)):
    return service.to_out(service.update(tenant.id, widget_id, body))


@router.delete("/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget(widget_id: str, tenant: Tenant = Depends(get_current_tenant),
                  service: WidgetService = Depends(get_widget_service)):
    service.delete(tenant.id, widget_id)


@router.post("/{widget_id}/rotate-key", response_model=WidgetOut)
def rotate_key(widget_id: str, tenant: Tenant = Depends(get_current_tenant),
               service: WidgetService = Depends(get_widget_service)):
    return service.to_out(service.rotate_key(tenant.id, widget_id))
