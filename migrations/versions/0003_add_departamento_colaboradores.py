"""Add departamento column to colaboradores table.

Revision ID: 0003_add_departamento_colaboradores
Revises: 0002_add_cargo_colaboradores
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_add_departamento_colaboradores"
down_revision: Union[str, None] = "0002_add_cargo_colaboradores"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("colaboradores") as batch_op:
        batch_op.add_column(sa.Column("departamento", sa.String(length=160), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("colaboradores") as batch_op:
        batch_op.drop_column("departamento")
