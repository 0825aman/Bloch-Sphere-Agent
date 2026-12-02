"""Initial schema — projects, circuits, circuit_history, simulation_results

Revision ID: 0001
Revises:
Create Date: 2026-12-01
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("project_id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "circuits",
        sa.Column("circuit_id", sa.String(), primary_key=True),
        sa.Column("project_id", sa.String(), sa.ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("circuit_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "circuit_history",
        sa.Column("mutation_id", sa.String(), primary_key=True),
        sa.Column("circuit_id", sa.String(), sa.ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_version", sa.Integer(), nullable=False),
        sa.Column("to_version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("actor", sa.String(), nullable=False),
        sa.Column("summary", sa.String()),
        sa.Column("before_json", sa.JSON(), nullable=False),
        sa.Column("after_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "simulation_results",
        sa.Column("simulation_id", sa.String(), primary_key=True),
        sa.Column("circuit_id", sa.String(), sa.ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False),
        sa.Column("circuit_version", sa.Integer(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("simulated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("simulation_results")
    op.drop_table("circuit_history")
    op.drop_table("circuits")
    op.drop_table("projects")
