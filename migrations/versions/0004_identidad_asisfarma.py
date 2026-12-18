"""Create identidad_frases table for Identidad AsisFarma module.

Revision ID: 0004_identidad_asisfarma
Revises: 0003_add_departamento_colaboradores
Create Date: 2026-12-18 01:32:00
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_identidad_asisfarma"
down_revision = "0003_add_departamento_colaboradores"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "identidad_frases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("colaborador_id", sa.Integer(), nullable=False),
        sa.Column("colaborador_nombre_historico", sa.String(length=245), nullable=False),
        sa.Column("colaborador_cargo_historico", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("colaborador_area_historica", sa.String(length=120), nullable=False),
        sa.Column("colaborador_departamento_historico", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("colaborador_ciudad_historica", sa.String(length=120), nullable=False),
        sa.Column("frase", sa.String(length=250), nullable=False),
        sa.Column("clave_idempotencia", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["colaborador_id"], ["colaboradores.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("colaborador_id", name="uq_identidad_frases_colaborador_id"),
    )
    op.create_index("ix_identidad_frases_codigo", "identidad_frases", ["codigo"], unique=True)
    op.create_index("ix_identidad_frases_colaborador_id", "identidad_frases", ["colaborador_id"], unique=True)
    op.create_index("ix_identidad_frases_clave_idempotencia", "identidad_frases", ["clave_idempotencia"], unique=True)
    op.create_index("ix_identidad_frases_created_at", "identidad_frases", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_identidad_frases_created_at", table_name="identidad_frases")
    op.drop_index("ix_identidad_frases_clave_idempotencia", table_name="identidad_frases")
    op.drop_index("ix_identidad_frases_colaborador_id", table_name="identidad_frases")
    op.drop_index("ix_identidad_frases_codigo", table_name="identidad_frases")
    op.drop_table("identidad_frases")
