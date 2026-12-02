"""Phase 3 simulation tables — execution_runs + simulation_results extensions.

Revision ID: 0002_phase3_simulation
Revises: 0001_initial_schema
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa

revision = '0002_phase3_simulation'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Create execution_runs table ───────────────────────────────────────────
    op.create_table(
        'execution_runs',
        sa.Column('run_id',          sa.String(),  primary_key=True, nullable=False),
        sa.Column('circuit_id',      sa.String(),  sa.ForeignKey('circuits.circuit_id', ondelete='CASCADE'), nullable=False),
        sa.Column('circuit_version', sa.Integer(), nullable=False),
        sa.Column('status',          sa.String(),  nullable=False, server_default='idle'),
        sa.Column('num_steps',       sa.Integer(), nullable=True),
        sa.Column('started_at',      sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at',    sa.DateTime(), nullable=True),
    )
    op.create_index('ix_execution_runs_circuit_id', 'execution_runs', ['circuit_id'])

    # ── Add new columns to simulation_results ────────────────────────────────
    # SQLite supports ADD COLUMN but not complex constraints; nullable columns only.
    with op.batch_alter_table('simulation_results') as batch_op:
        batch_op.add_column(sa.Column('step_index', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('run_id',     sa.String(),  nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('simulation_results') as batch_op:
        batch_op.drop_column('run_id')
        batch_op.drop_column('step_index')
    op.drop_index('ix_execution_runs_circuit_id', table_name='execution_runs')
    op.drop_table('execution_runs')
