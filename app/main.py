"""FastAPI application entry point for IMPULSO - Asisfarma V1.0."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import ASSETS_DIR, WEB_DIR, get_settings
from app.core.database import get_session_factory, init_engine
from app.core.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
)
from app.core.logging import configure_logging
from app.core.security import SecurityHeadersMiddleware
from app.modules.administracion.router import router as admin_router
from app.modules.autenticacion.router import router as auth_router
from app.modules.autenticacion.service import ensure_initial_admin
from app.modules.colaboradores.router import (
    admin_router as colaboradores_admin_router,
    public_router as colaboradores_public_router,
)
from app.modules.galeria.router import (
    admin_router as galeria_admin_router,
    public_router as galeria_public_router,
)
from app.modules.postulaciones.router import (
    admin_router as postulaciones_admin_router,
    public_router as postulaciones_public_router,
)
from app.modules.identidad.router import (
    admin_router as identidad_admin_router,
    public_router as identidad_public_router,
)
from app.modules.respaldos.router import router as respaldos_router
from scripts.seed_gallery import seed_initial_gallery


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging()
    settings.validate_production_requirements()
    settings.ensure_directories()
    init_engine()

    session_factory = get_session_factory()
    db = session_factory()
    try:
        # Only seed if tables already exist (migrations run via alembic / scripts.start)
        try:
            db.execute(text("SELECT 1 FROM administrador LIMIT 1"))
            ensure_initial_admin(db)
            seed_initial_gallery(db)
        except Exception:
            pass
    finally:
        db.close()

    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="IMPULSO · Asisfarma",
        version=settings.APP_VERSION,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # API routers
    app.include_router(colaboradores_public_router)
    app.include_router(galeria_public_router)
    app.include_router(postulaciones_public_router)
    app.include_router(identidad_public_router)
    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(colaboradores_admin_router)
    app.include_router(galeria_admin_router)
    app.include_router(postulaciones_admin_router)
    app.include_router(identidad_admin_router)
    app.include_router(respaldos_router)

    # Static assets (only public brand assets, fonts, CSS, JS, gallery defaults)
    if ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    @app.get("/health", tags=["infrastructure"])
    def healthcheck():
        session_factory = get_session_factory()
        db = session_factory()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    def serve_public_home():
        return RedirectResponse(url="/identidad-asisfarma", status_code=302)

    @app.get("/impulso", include_in_schema=False)
    def serve_impulso_home():
        return FileResponse(WEB_DIR / "public" / "index.html")

    @app.get("/identidad-asisfarma", include_in_schema=False)
    def serve_identidad_home():
        return FileResponse(WEB_DIR / "public" / "identidad.html")

    @app.get("/admin/login", include_in_schema=False)
    def serve_admin_login():
        return FileResponse(WEB_DIR / "admin" / "login.html")

    @app.get("/admin", include_in_schema=False)
    def serve_admin_panel():
        return FileResponse(WEB_DIR / "admin" / "index.html")

    return app


app = create_app()
