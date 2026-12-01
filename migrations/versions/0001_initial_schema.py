"""Initial schema for IMPULSO Asisfarma V1.0.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "areas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("nombre_normalizado", sa.String(length=120), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre_normalizado"),
    )
    op.create_index("ix_areas_nombre_normalizado", "areas", ["nombre_normalizado"], unique=True)

    op.create_table(
        "ciudades",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("nombre_normalizado", sa.String(length=120), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre_normalizado"),
    )
    op.create_index("ix_ciudades_nombre_normalizado", "ciudades", ["nombre_normalizado"], unique=True)

    op.create_table(
        "colaboradores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("codigo_empleado", sa.String(length=64), nullable=False),
        sa.Column("nombres", sa.String(length=120), nullable=False),
        sa.Column("apellidos", sa.String(length=120), nullable=False),
        sa.Column("nombre_completo", sa.String(length=245), nullable=False),
        sa.Column("nombre_normalizado", sa.String(length=245), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("ciudad_id", sa.Integer(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["ciudad_id"], ["ciudades.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo_empleado"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index("ix_colaboradores_activo", "colaboradores", ["activo"], unique=False)
    op.create_index("ix_colaboradores_activo_nombre", "colaboradores", ["activo", "nombre_normalizado"], unique=False)
    op.create_index("ix_colaboradores_codigo_empleado", "colaboradores", ["codigo_empleado"], unique=True)
    op.create_index("ix_colaboradores_nombre_normalizado", "colaboradores", ["nombre_normalizado"], unique=False)
    op.create_index("ix_colaboradores_public_id", "colaboradores", ["public_id"], unique=True)

    op.create_table(
        "importaciones",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nombre_archivo", sa.String(length=255), nullable=False),
        sa.Column("total_registros", sa.Integer(), nullable=False),
        sa.Column("registros_nuevos", sa.Integer(), nullable=False),
        sa.Column("registros_actualizados", sa.Integer(), nullable=False),
        sa.Column("registros_sin_cambios", sa.Integer(), nullable=False),
        sa.Column("registros_invalidos", sa.Integer(), nullable=False),
        sa.Column("resultado", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "imagenes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("tipo", sa.String(length=32), nullable=False),
        sa.Column("categoria", sa.String(length=64), nullable=False),
        sa.Column("nombre", sa.String(length=160), nullable=False),
        sa.Column("ruta_relativa", sa.String(length=500), nullable=False),
        sa.Column("ruta_fotograma_pdf", sa.String(length=500), nullable=True),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("tamano_bytes", sa.Integer(), nullable=False),
        sa.Column("ancho", sa.Integer(), nullable=False),
        sa.Column("alto", sa.Integer(), nullable=False),
        sa.Column("hash_sha256", sa.String(length=64), nullable=False),
        sa.Column("origen", sa.String(length=64), nullable=False),
        sa.Column("licencia", sa.String(length=160), nullable=False),
        sa.Column("atribucion", sa.String(length=255), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index("ix_imagenes_activo", "imagenes", ["activo"], unique=False)
    op.create_index("ix_imagenes_categoria", "imagenes", ["categoria"], unique=False)
    op.create_index("ix_imagenes_hash_sha256", "imagenes", ["hash_sha256"], unique=False)
    op.create_index("ix_imagenes_public_id", "imagenes", ["public_id"], unique=True)
    op.create_index("ix_imagenes_tipo", "imagenes", ["tipo"], unique=False)

    op.create_table(
        "postulaciones",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("postulante_id", sa.Integer(), nullable=False),
        sa.Column("nominado_id", sa.Integer(), nullable=False),
        sa.Column("postulante_nombre_historico", sa.String(length=245), nullable=False),
        sa.Column("postulante_area_historica", sa.String(length=120), nullable=False),
        sa.Column("postulante_ciudad_historica", sa.String(length=120), nullable=False),
        sa.Column("nominado_nombre_historico", sa.String(length=245), nullable=False),
        sa.Column("nominado_area_historica", sa.String(length=120), nullable=False),
        sa.Column("nominado_ciudad_historica", sa.String(length=120), nullable=False),
        sa.Column("historia", sa.Text(), nullable=False),
        sa.Column("gracias_opcional", sa.Text(), nullable=True),
        sa.Column("imagen_id", sa.Integer(), nullable=True),
        sa.Column("autorizaciones", sa.Text(), nullable=False),
        sa.Column("version_autorizaciones", sa.String(length=20), nullable=False),
        sa.Column("version_plantilla_pdf", sa.String(length=20), nullable=False),
        sa.Column("clave_idempotencia", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("postulante_id != nominado_id", name="ck_postulante_diff_nominado"),
        sa.ForeignKeyConstraint(["imagen_id"], ["imagenes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["nominado_id"], ["colaboradores.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["postulante_id"], ["colaboradores.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("clave_idempotencia"),
        sa.UniqueConstraint("codigo"),
    )
    op.create_index("ix_postulaciones_clave_idempotencia", "postulaciones", ["clave_idempotencia"], unique=True)
    op.create_index("ix_postulaciones_codigo", "postulaciones", ["codigo"], unique=True)
    op.create_index("ix_postulaciones_created_at", "postulaciones", ["created_at"], unique=False)
    op.create_index("ix_postulaciones_created_at_desc", "postulaciones", ["created_at"], unique=False)
    op.create_index("ix_postulaciones_nominado_id", "postulaciones", ["nominado_id"], unique=False)
    op.create_index("ix_postulaciones_postulante_id", "postulaciones", ["postulante_id"], unique=False)

    op.create_table(
        "administrador",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("usuario", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("ultimo_acceso", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("usuario"),
    )

    op.create_table(
        "sesiones_administrativas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["administrador.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_sesiones_administrativas_expires_at", "sesiones_administrativas", ["expires_at"], unique=False)
    op.create_index("ix_sesiones_administrativas_token_hash", "sesiones_administrativas", ["token_hash"], unique=True)

    op.create_table(
        "configuracion",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clave", sa.String(length=100), nullable=False),
        sa.Column("valor", sa.Text(), nullable=False),
        sa.Column("descripcion", sa.String(length=255), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("clave"),
    )
    op.create_index("ix_configuracion_clave", "configuracion", ["clave"], unique=True)

    op.create_table(
        "auditoria_tecnica",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evento", sa.String(length=64), nullable=False),
        sa.Column("detalle", sa.String(length=500), nullable=False),
        sa.Column("ip_origen", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auditoria_tecnica_created_at", "auditoria_tecnica", ["created_at"], unique=False)
    op.create_index("ix_auditoria_tecnica_evento", "auditoria_tecnica", ["evento"], unique=False)


def downgrade() -> None:
    op.drop_table("auditoria_tecnica")
    op.drop_table("configuracion")
    op.drop_table("sesiones_administrativas")
    op.drop_table("administrador")
    op.drop_table("postulaciones")
    op.drop_table("imagenes")
    op.drop_table("importaciones")
    op.drop_table("colaboradores")
    op.drop_table("ciudades")
    op.drop_table("areas")
