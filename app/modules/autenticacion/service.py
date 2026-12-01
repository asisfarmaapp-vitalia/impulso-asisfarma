"""Authentication service with Argon2id and revocable DB-backed sessions."""

from datetime import timedelta, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, UnauthorizedError
from app.core.security import (
    generate_csrf_token,
    generate_random_token,
    hash_password,
    hash_token,
    utc_now,
    verify_password,
)
from app.modules.administracion.models import AuditoriaEvento
from app.modules.autenticacion.models import Administrador, SesionAdmin


def ensure_initial_admin(db: Session) -> None:
    """Create the single initial admin only when no admin exists yet."""
    settings = get_settings()
    existing_count = db.query(Administrador).count()
    if existing_count > 0:
        return

    username = settings.ADMIN_INITIAL_USERNAME.strip()
    password = settings.ADMIN_INITIAL_PASSWORD
    if not username or not password:
        if settings.is_production:
            raise RuntimeError(
                "FATAL: No existe administrador en BD y faltan ADMIN_INITIAL_USERNAME / ADMIN_INITIAL_PASSWORD."
            )
        return

    admin = Administrador(
        usuario=username,
        password_hash=hash_password(password),
        activo=True,
    )
    db.add(admin)
    db.add(
        AuditoriaEvento(
            evento="ADMIN_INICIALIZADO",
            detalle=f"Administrador inicial creado: {username}",
            ip_origen="system",
        )
    )
    db.commit()


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def login(self, usuario: str, password: str, ip_origen: str = "") -> tuple[str, str, Administrador]:
        admin = self.db.scalar(select(Administrador).where(Administrador.usuario == usuario.strip()))
        if not admin or not admin.activo or not verify_password(admin.password_hash, password):
            self.db.add(
                AuditoriaEvento(
                    evento="LOGIN_FALLIDO",
                    detalle=f"Intento fallido para usuario={usuario.strip()[:64]}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()
            raise UnauthorizedError("Usuario o contraseña incorrectos.", code="invalid_credentials")

        raw_token = generate_random_token(32)
        now = utc_now()
        expires = now + timedelta(minutes=self.settings.SESSION_TTL_MINUTES)

        session_rec = SesionAdmin(
            admin_id=admin.id,
            token_hash=hash_token(raw_token),
            created_at=now,
            expires_at=expires,
            activo=True,
            last_activity_at=now,
        )
        admin.ultimo_acceso = now
        self.db.add(session_rec)
        self.db.add(
            AuditoriaEvento(
                evento="LOGIN_EXITOSO",
                detalle=f"Inicio de sesión de {admin.usuario}",
                ip_origen=ip_origen,
            )
        )
        self.db.commit()
        csrf_token = generate_csrf_token(raw_token)
        return raw_token, csrf_token, admin

    def validate_session(self, raw_token: str | None) -> tuple[SesionAdmin, Administrador] | None:
        if not raw_token:
            return None
        t_hash = hash_token(raw_token)
        session_rec = self.db.scalar(
            select(SesionAdmin).where(
                SesionAdmin.token_hash == t_hash,
                SesionAdmin.activo.is_(True),
            )
        )
        if not session_rec:
            return None

        now = utc_now()
        exp = session_rec.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= now:
            session_rec.activo = False
            self.db.commit()
            return None

        if not session_rec.admin or not session_rec.admin.activo:
            return None

        session_rec.last_activity_at = now
        self.db.commit()
        return session_rec, session_rec.admin

    def logout(self, raw_token: str | None, ip_origen: str = "") -> None:
        if not raw_token:
            return
        t_hash = hash_token(raw_token)
        session_rec = self.db.scalar(select(SesionAdmin).where(SesionAdmin.token_hash == t_hash))
        if session_rec and session_rec.activo:
            session_rec.activo = False
            self.db.add(
                AuditoriaEvento(
                    evento="LOGOUT",
                    detalle=f"Cierre de sesión de {session_rec.admin.usuario}",
                    ip_origen=ip_origen,
                )
            )
            self.db.commit()

    def change_password(
        self,
        admin: Administrador,
        current_session_id: int,
        current_password: str,
        new_password: str,
        ip_origen: str = "",
    ) -> None:
        if not verify_password(admin.password_hash, current_password):
            raise AppError("La contraseña actual es incorrecta.", code="wrong_password")
        if current_password == new_password:
            raise AppError("La nueva contraseña debe ser diferente a la actual.", code="same_password")

        admin.password_hash = hash_password(new_password)
        # Revoke all other sessions
        self.db.execute(
            update(SesionAdmin)
            .where(SesionAdmin.admin_id == admin.id, SesionAdmin.id != current_session_id)
            .values(activo=False)
        )
        self.db.add(
            AuditoriaEvento(
                evento="CAMBIO_PASSWORD",
                detalle=f"Contraseña actualizada para {admin.usuario}",
                ip_origen=ip_origen,
            )
        )
        self.db.commit()
