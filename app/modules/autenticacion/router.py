"""HTTP router for admin authentication."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import RateLimitError
from app.core.security import generate_csrf_token, get_client_ip, rate_limiter
from app.modules.autenticacion.dependencies import (
    SESSION_COOKIE_NAME,
    AdminContext,
    require_admin_csrf,
    require_admin_session,
)
from app.modules.autenticacion.schemas import (
    AdminLoginRequest,
    AdminPasswordChangeRequest,
    AdminSessionResponse,
)
from app.modules.autenticacion.service import AuthService


router = APIRouter(prefix="/api/v1/admin", tags=["admin-auth"])


@router.post("/login", response_model=AdminSessionResponse)
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"admin_login:{ip}", max_requests=10, window_seconds=300):
        raise RateLimitError("Demasiados intentos de inicio de sesión. Espera unos minutos.")

    settings = get_settings()
    service = AuthService(db)
    raw_token, csrf_token, admin = service.login(payload.usuario, payload.password, ip_origen=ip)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        max_age=settings.SESSION_TTL_MINUTES * 60,
        path="/",
    )
    return AdminSessionResponse(authenticated=True, usuario=admin.usuario, csrf_token=csrf_token)


@router.post("/logout")
def admin_logout(
    request: Request,
    response: Response,
    ctx: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    AuthService(db).logout(ctx.raw_token, ip_origen=ip)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/session", response_model=AdminSessionResponse)
def admin_session(ctx: AdminContext = Depends(require_admin_session)):
    return AdminSessionResponse(
        authenticated=True,
        usuario=ctx.admin.usuario,
        csrf_token=generate_csrf_token(ctx.raw_token),
    )


@router.put("/password")
def admin_change_password(
    payload: AdminPasswordChangeRequest,
    request: Request,
    ctx: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    AuthService(db).change_password(
        admin=ctx.admin,
        current_session_id=ctx.session.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_origen=ip,
    )
    return {"ok": True, "message": "Contraseña actualizada correctamente."}
