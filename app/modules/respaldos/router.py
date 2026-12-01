"""HTTP router for manual administrative backups."""

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_client_ip
from app.modules.autenticacion.dependencies import AdminContext, require_admin_csrf
from app.services.backup_service import create_consistent_backup_zip


router = APIRouter(prefix="/api/v1/admin", tags=["admin-backup"])


@router.post("/backup")
async def generar_respaldo(
    request: Request,
    background_tasks: BackgroundTasks,
    _: AdminContext = Depends(require_admin_csrf),
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    filename, zip_path = await run_in_threadpool(create_consistent_backup_zip, db, ip)
    background_tasks.add_task(zip_path.unlink, missing_ok=True)
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=filename,
        headers={
            "X-Backup-Warning": "Este respaldo contiene informacion personal; almacenalo de forma segura fuera del servidor."
        },
    )
