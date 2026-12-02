"""Phase 6 production hardening — user_sessions ledger and composite indexes.

Revision ID: 0005_phase6_production
Revises: 0004_phase5_agentic
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa

revision = "0005_phase6_production"
down_revision = "0004_phase5_agentic"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_sessions",
        sa.Column("session_id", sa.String(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("user_agent", sa.String(), nullable=True),
    )

    op.create_index(
        "idx_history_circuit_version",
        "circuit_history",
        ["circuit_id", "to_version"],
    )
    op.create_index(
        "idx_sim_circuit_ver_time",
        "simulation_results",
        ["circuit_id", "circuit_version", "simulated_at"],
    )
    op.create_index(
        "idx_exec_runs_circuit_time",
        "execution_runs",
        ["circuit_id", "run_type", "started_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_exec_runs_circuit_time", table_name="execution_runs")
    op.drop_index("idx_sim_circuit_ver_time", table_name="simulation_results")
    op.drop_index("idx_history_circuit_version", table_name="circuit_history")
    op.drop_table("user_sessions")
