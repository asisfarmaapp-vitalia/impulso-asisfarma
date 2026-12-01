"""Consistent manual backup service using native SQLite backup API and ZIP manifest."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from zoneinfo import ZoneInfo
import zipfile

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import StorageFullError
from app.modules.administracion.models import AuditoriaEvento
from app.modules.colaboradores.models import Colaborador
from app.modules.postulaciones.models import Postulacion


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_consistent_backup_zip(db: Session, ip_origen: str = "") -> tuple[str, Path]:
    """Create a consistent backup ZIP archive in temp_dir and return (filename, path)."""
    settings = get_settings()
    settings.ensure_directories()

    usage = shutil.disk_usage(settings.resolved_data_dir)
    if usage.free < 20 * 1024 * 1024:
        raise StorageFullError("No hay espacio suficiente en el disco para generar el respaldo.")

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(ZoneInfo(settings.APP_TIMEZONE))
    stamp = now_local.strftime("%Y%m%d_%H%M%S")
    zip_filename = f"IMPULSO_BACKUP_{stamp}.zip"

    temp_db_copy = settings.temp_dir / f"backup_db_{stamp}.db"
    zip_path = settings.temp_dir / zip_filename

    try:
        # 1. Native SQLite online backup (consistent with WAL)
        src_conn = sqlite3.connect(str(settings.db_path), timeout=settings.SQLITE_BUSY_TIMEOUT_MS / 1000.0)
        dst_conn = sqlite3.connect(str(temp_db_copy))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        # Gather counts and schema version
        total_postulaciones = db.scalar(select(func.count(Postulacion.id))) or 0
        total_colaboradores = db.scalar(select(func.count(Colaborador.id))) or 0
        try:
            alembic_rev = db.scalar(text("SELECT version_num FROM alembic_version LIMIT 1")) or "unknown"
        except Exception:
            alembic_rev = "unknown"

        manifest_files: list[dict] = []

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Add database
            db_arcname = "database/impulso.db"
            zf.write(temp_db_copy, arcname=db_arcname)
            manifest_files.append(
                {
                    "path": db_arcname,
                    "size_bytes": temp_db_copy.stat().st_size,
                    "sha256": _sha256_file(temp_db_copy),
                }
            )

            # Add persistent folders (uploads, gallery, templates)
            for folder_name in ("uploads", "gallery", "templates"):
                base_folder = settings.resolved_data_dir / folder_name
                if not base_folder.exists():
                    continue
                for file_path in sorted(base_folder.rglob("*")):
                    if file_path.is_file() and not file_path.name.startswith(".tmp_"):
                        rel_arc = file_path.relative_to(settings.resolved_data_dir).as_posix()
                        zf.write(file_path, arcname=rel_arc)
                        manifest_files.append(
                            {
                                "path": rel_arc,
                                "size_bytes": file_path.stat().st_size,
                                "sha256": _sha256_file(file_path),
                            }
                        )

            manifest = {
                "generated_at_utc": now_utc.isoformat(),
                "generated_at_local": now_local.isoformat(),
                "app_name": settings.APP_NAME,
                "app_version": settings.APP_VERSION,
                "schema_version": alembic_rev,
                "total_postulaciones": total_postulaciones,
                "total_colaboradores": total_colaboradores,
                "files": manifest_files,
            }
            zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        db.add(
            AuditoriaEvento(
                evento="RESPALDO_GENERADO",
                detalle=f"Archivo={zip_filename}, postulaciones={total_postulaciones}, archivos={len(manifest_files)}",
                ip_origen=ip_origen,
            )
        )
        db.commit()
        return zip_filename, zip_path
    finally:
        temp_db_copy.unlink(missing_ok=True)
