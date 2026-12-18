"""Add inspiracion column to identidad_frases.

Revision ID: 0005_identidad_inspiracion
Revises: 0004_identidad_asisfarma
Create Date: 2026-12-18 01:50:00
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_identidad_inspiracion"
down_revision = "0004_identidad_asisfarma"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "identidad_frases",
        sa.Column("inspiracion", sa.String(length=520), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("identidad_frases", "inspiracion")
