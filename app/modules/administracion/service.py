"""Service for admin dashboard metrics, disk monitoring, and audit log queries."""

from datetime import datetime, time, timedelta, timezone
import shutil
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.administracion.models import AuditoriaEvento
from app.modules.administracion.schemas import (
    AuditoriaItem,
    CatalogosFilterResponse,
    DashboardResponse,
    DiskUsageSchema,
    SeriesItem,
)
from app.modules.catalogos.models import Area, Ciudad
from app.modules.colaboradores.models import Colaborador
from app.modules.postulaciones.models import Postulacion


class AdministracionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def get_disk_usage(self) -> DiskUsageSchema:
        self.settings.ensure_directories()
        usage = shutil.disk_usage(self.settings.resolved_data_dir)
        percent = round((usage.used / usage.total) * 100.0, 2) if usage.total > 0 else 0.0
        status_str = "ok"
        if percent >= self.settings.DISK_CRITICAL_PERCENT:
            status_str = "critical"
        elif percent >= self.settings.DISK_WARNING_PERCENT:
            status_str = "warning"
        return DiskUsageSchema(
            total_bytes=usage.total,
            used_bytes=usage.used,
            free_bytes=usage.free,
            used_percent=percent,
            status=status_str,
            warning_percent=self.settings.DISK_WARNING_PERCENT,
            critical_percent=self.settings.DISK_CRITICAL_PERCENT,
        )

    def get_dashboard(self, fecha_desde: str | None = None, fecha_hasta: str | None = None) -> DashboardResponse:
        tz = ZoneInfo(self.settings.APP_TIMEZONE)
        now_local = datetime.now(tz)

        if fecha_desde:
            d_from = datetime.strptime(fecha_desde.strip(), "%Y-%m-%d").date()
            dt_from = datetime.combine(d_from, time.min, tzinfo=tz).astimezone(timezone.utc)
        else:
            dt_from = (now_local - timedelta(days=30)).astimezone(timezone.utc)

        if fecha_hasta:
            d_to = datetime.strptime(fecha_hasta.strip(), "%Y-%m-%d").date()
            dt_to = datetime.combine(d_to, time.max, tzinfo=tz).astimezone(timezone.utc)
        else:
            dt_to = now_local.astimezone(timezone.utc)

        total_post = self.db.scalar(select(func.count(Postulacion.id))) or 0
        total_activos = self.db.scalar(select(func.count(Colaborador.id)).where(Colaborador.activo.is_(True))) or 0
        col_nominan = self.db.scalar(select(func.count(func.distinct(Postulacion.postulante_id)))) or 0
        col_nominados = self.db.scalar(select(func.count(func.distinct(Postulacion.nominado_id)))) or 0

        post_periodo = self.db.scalar(
            select(func.count(Postulacion.id)).where(
                Postulacion.created_at >= dt_from,
                Postulacion.created_at <= dt_to,
            )
        ) or 0

        con_imagen = self.db.scalar(
            select(func.count(Postulacion.id)).where(Postulacion.imagen_id.is_not(None))
        ) or 0
        sin_imagen = total_post - con_imagen

        # Monthly breakdown (converted to Bogota local time in Python for accuracy)
        all_dates = self.db.scalars(select(Postulacion.created_at)).all()
        month_counts: dict[str, int] = {}
        for dt in all_dates:
            dt_utc = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            ym = dt_utc.astimezone(tz).strftime("%Y-%m")
            month_counts[ym] = month_counts.get(ym, 0) + 1
        por_mes = [SeriesItem(label=k, count=v) for k, v in sorted(month_counts.items())[-12:]]

        # Participation by area (received recognitions)
        area_rows = self.db.execute(
            select(Postulacion.nominado_area_historica, func.count(Postulacion.id))
            .group_by(Postulacion.nominado_area_historica)
            .order_by(func.count(Postulacion.id).desc())
        ).all()
        por_area = [SeriesItem(label=r[0], count=r[1]) for r in area_rows]

        # Participation by city (received recognitions)
        city_rows = self.db.execute(
            select(Postulacion.nominado_ciudad_historica, func.count(Postulacion.id))
            .group_by(Postulacion.nominado_ciudad_historica)
            .order_by(func.count(Postulacion.id).desc())
        ).all()
        por_ciudad = [SeriesItem(label=r[0], count=r[1]) for r in city_rows]

        return DashboardResponse(
            total_postulaciones=total_post,
            total_colaboradores_activos=total_activos,
            colaboradores_que_nominan=col_nominan,
            colaboradores_nominados=col_nominados,
            postulaciones_periodo=post_periodo,
            postulaciones_con_imagen=con_imagen,
            postulaciones_sin_imagen=sin_imagen,
            disco=self.get_disk_usage(),
            por_mes=por_mes,
            por_area=por_area,
            por_ciudad=por_ciudad,
        )

    def get_filter_catalogs(self) -> CatalogosFilterResponse:
        areas = list(self.db.scalars(select(Area.nombre).where(Area.activo.is_(True)).order_by(Area.nombre.asc())).all())
        ciudades = list(self.db.scalars(select(Ciudad.nombre).where(Ciudad.activo.is_(True)).order_by(Ciudad.nombre.asc())).all())
        departamentos = list(
            self.db.scalars(
                select(Colaborador.departamento)
                .where(Colaborador.activo.is_(True), Colaborador.departamento != "")
                .distinct()
                .order_by(Colaborador.departamento.asc())
            ).all()
        )
        return CatalogosFilterResponse(areas=areas, ciudades=ciudades, departamentos=departamentos)

    def list_auditoria(self, limit: int = 50) -> list[AuditoriaItem]:
        rows = self.db.scalars(
            select(AuditoriaEvento).order_by(AuditoriaEvento.created_at.desc(), AuditoriaEvento.id.desc()).limit(limit)
        ).all()
        return [
            AuditoriaItem(
                id=r.id,
                evento=r.evento,
                detalle=r.detalle,
                ip_origen=r.ip_origen,
                created_at=r.created_at,
            )
            for r in rows
        ]
