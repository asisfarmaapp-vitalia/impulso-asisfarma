"""Production and local startup script: validate env, disk, run Alembic migrations, seed, and launch Uvicorn."""

import os
from pathlib import Path
import sys

from alembic import command
from alembic.config import Config
import uvicorn

from app.core.config import BASE_DIR, get_settings
from app.core.database import get_session_factory, init_engine
from app.core.logging import configure_logging
from app.modules.autenticacion.service import ensure_initial_admin
from scripts.seed_gallery import seed_initial_gallery


def run_startup_sequence() -> None:
    logger = configure_logging()
    settings = get_settings()

    logger.info("Validando configuracion de entorno (%s)...", settings.APP_ENV)
    settings.validate_production_requirements()
    settings.ensure_directories()

    logger.info("Ejecutando migraciones Alembic pendientes...")
    alembic_cfg = Config(str(BASE_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    command.upgrade(alembic_cfg, "head")

    init_engine()
    session_factory = get_session_factory()
    db = session_factory()
    try:
        ensure_initial_admin(db)
        seed_initial_gallery(db)
    finally:
        db.close()
    logger.info("Inicializacion completada correctamente.")


def main() -> None:
    run_startup_sequence()
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        workers=1,
        log_level=get_settings().LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
