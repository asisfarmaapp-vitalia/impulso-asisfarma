"""FastAPI dependencies for admin authentication and CSRF verification."""

from dataclasses import dataclass
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import verify_csrf_token
from app.modules.autenticacion.models import Administrador, SesionAdmin
from app.modules.autenticacion.service import AuthService


SESSION_COOKIE_NAME = "impulso_admin_session"


@dataclass
class AdminContext:
    admin: Administrador
    session: SesionAdmin
    raw_token: str


def require_admin_session(request: Request, db: Session = Depends(get_db)) -> AdminContext:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    service = AuthService(db)
    validated = service.validate_session(raw_token)
    if not validated:
        raise UnauthorizedError("Sesión administrativa no válida o expirada.")
    session_rec, admin = validated
    return AdminContext(admin=admin, session=session_rec, raw_token=raw_token or "")


def require_admin_csrf(request: Request, ctx: AdminContext = Depends(require_admin_session)) -> AdminContext:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_header = request.headers.get("X-CSRF-Token")
        if not verify_csrf_token(ctx.raw_token, csrf_header):
            raise ForbiddenError("Token CSRF inválido o ausente.", code="invalid_csrf")
    return ctx
