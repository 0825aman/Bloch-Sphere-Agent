"""Phase 5 agentic interaction, activity streaming, approvals, and ownership columns.

Revision ID: 0004_phase5_agentic
Revises: 0003_phase4_agent
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_phase5_agentic"
down_revision = "0003_phase4_agent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("owner_session_id", sa.String(), nullable=True))
        batch_op.create_index("idx_projects_owner_session", ["owner_session_id"])

    with op.batch_alter_table("circuits") as batch_op:
        batch_op.add_column(sa.Column("owner_session_id", sa.String(), nullable=True))
        batch_op.create_index("idx_circuits_owner_session", ["owner_session_id"])

    with op.batch_alter_table("execution_runs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "run_type",
                sa.String(),
                nullable=False,
                server_default="statevector",
            )
        )
        batch_op.add_column(sa.Column("result_json", sa.JSON(), nullable=True))

    op.create_table(
        "agent_executions",
        sa.Column("execution_id", sa.String(), primary_key=True, nullable=False),
        sa.Column(
            "circuit_id",
            sa.String(),
            sa.ForeignKey("circuits.circuit_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_id", sa.String(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="running"),
        sa.Column("user_message", sa.Text(), nullable=False),
        sa.Column("assistant_message", sa.Text(), nullable=True),
        sa.Column("reasoning_summary", sa.Text(), nullable=True),
        sa.Column("provider", sa.String(), nullable=True),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("circuit_version_start", sa.Integer(), nullable=False),
        sa.Column("circuit_version_end", sa.Integer(), nullable=True),
        sa.Column("simulation_id", sa.String(), nullable=True),
        sa.Column("checkpoint_ref", sa.String(), nullable=True),
        sa.Column("nodes_visited_json", sa.JSON(), nullable=False),
        sa.Column("tool_calls_json", sa.JSON(), nullable=False),
        sa.Column("validation_summary_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("idx_agent_exec_circuit_time", "agent_executions", ["circuit_id", "created_at"])
    op.create_index("idx_agent_exec_session_time", "agent_executions", ["session_id", "created_at"])

    op.create_table(
        "agent_activity_events",
        sa.Column("event_id", sa.String(), primary_key=True, nullable=False),
        sa.Column(
            "execution_id",
            sa.String(),
            sa.ForeignKey("agent_executions.execution_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "circuit_id",
            sa.String(),
            sa.ForeignKey("circuits.circuit_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="completed"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tool_name", sa.String(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("circuit_version", sa.Integer(), nullable=True),
        sa.Column("operation_id", sa.String(), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_agent_activity_circuit_time", "agent_activity_events", ["circuit_id", "created_at"])
    op.create_index("idx_agent_activity_exec_time", "agent_activity_events", ["execution_id", "created_at"])

    op.create_table(
        "agent_approval_requests",
        sa.Column("approval_id", sa.String(), primary_key=True, nullable=False),
        sa.Column(
            "execution_id",
            sa.String(),
            sa.ForeignKey("agent_executions.execution_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "circuit_id",
            sa.String(),
            sa.ForeignKey("circuits.circuit_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("project_id", sa.String(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("operation_type", sa.String(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("operations_json", sa.JSON(), nullable=False),
        sa.Column("proposed_circuit_json", sa.JSON(), nullable=False),
        sa.Column("diff_json", sa.JSON(), nullable=False),
        sa.Column("validation_json", sa.JSON(), nullable=False),
        sa.Column("consequences_json", sa.JSON(), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("decided_by_session_id", sa.String(), nullable=True),
        sa.Column("applied_version", sa.Integer(), nullable=True),
        sa.Column("simulation_id", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "idx_agent_approval_circuit_status",
        "agent_approval_requests",
        ["circuit_id", "status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_agent_approval_circuit_status", table_name="agent_approval_requests")
    op.drop_table("agent_approval_requests")

    op.drop_index("idx_agent_activity_exec_time", table_name="agent_activity_events")
    op.drop_index("idx_agent_activity_circuit_time", table_name="agent_activity_events")
    op.drop_table("agent_activity_events")

    op.drop_index("idx_agent_exec_session_time", table_name="agent_executions")
    op.drop_index("idx_agent_exec_circuit_time", table_name="agent_executions")
    op.drop_table("agent_executions")

    with op.batch_alter_table("execution_runs") as batch_op:
        batch_op.drop_column("result_json")
        batch_op.drop_column("run_type")

    with op.batch_alter_table("circuits") as batch_op:
        batch_op.drop_index("idx_circuits_owner_session")
        batch_op.drop_column("owner_session_id")

    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_index("idx_projects_owner_session")
        batch_op.drop_column("owner_session_id")
