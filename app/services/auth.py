from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import SESSION_COOKIE, get_auth_service, get_current_tenant
from app.config import Settings, get_settings
from app.limiter import limiter
from app.models import Tenant
from app.schemas.auth import LoginIn, RegisterIn, TenantOut, TokenOut
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE, token,
        httponly=True,                       # invisible to JavaScript, so XSS can't steal it
        secure=settings.env == "prod",       # HTTPS-only in production
        samesite="lax",                      # not sent on cross-site fetch or form POST
        max_age=settings.token_ttl_hours * 3600,
        path="/",
    )


@router.post("/register", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().register_limit)
def register(request: Request, response: Response, body: RegisterIn,
             auth: AuthService = Depends(get_auth_service),
             settings: Settings = Depends(get_settings)):
    tenant = auth.register(body)
    set_session_cookie(response, auth.issue_token(tenant), settings)
    return tenant


@router.post("/login", response_model=TenantOut)
@limiter.limit(lambda: get_settings().login_limit)
def login(request: Request, response: Response, body: LoginIn,
          auth: AuthService = Depends(get_auth_service),
          settings: Settings = Depends(get_settings)):
    """For the dashboard: the token goes into an HttpOnly cookie, never the body."""
    tenant = auth.login(body.email, body.password)
    set_session_cookie(response, auth.issue_token(tenant), settings)
    return tenant


@router.post("/token", response_model=TokenOut)
@limiter.limit(lambda: get_settings().login_limit)
def token(request: Request, body: LoginIn, auth: AuthService = Depends(get_auth_service),
          settings: Settings = Depends(get_settings)):
    """For scripts, curl and tests: returns a Bearer token in the body."""
    tenant = auth.login(body.email, body.password)
    return TokenOut(access_token=auth.issue_token(tenant), expires_in=settings.token_ttl_hours * 3600)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(response: Response, tenant: Tenant = Depends(get_current_tenant),
               auth: AuthService = Depends(get_auth_service)):
    auth.logout_all(tenant)
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=TenantOut)
def me(tenant: Tenant = Depends(get_current_tenant)):
    return tenant
