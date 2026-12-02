"""Phase 4 agent tables — conversation_messages and agent_rate_limits.

Revision ID: 0003_phase4_agent
Revises: 0002_phase3_simulation
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_phase4_agent"
down_revision = "0002_phase3_simulation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.String(), primary_key=True, nullable=False),
        sa.Column("project_id", sa.String(), nullable=False),
        sa.Column("circuit_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("tool_name", sa.String(), nullable=True),
        sa.Column("tool_input", sa.Text(), nullable=True),
        sa.Column("tool_output", sa.Text(), nullable=True),
        sa.Column("is_summary", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "idx_conv_thread",
        "conversation_messages",
        ["thread_id", "created_at"],
    )
    op.create_index(
        "idx_conv_circuit",
        "conversation_messages",
        ["circuit_id", "created_at"],
    )

    op.create_table(
        "agent_rate_limits",
        sa.Column("id", sa.String(), primary_key=True, nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("circuit_id", sa.String(), nullable=True),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("status", sa.String(), nullable=False, server_default="success"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "idx_rate_limit_session_time",
        "agent_rate_limits",
        ["session_id", "created_at"],
    )
    op.create_index(
        "idx_rate_limit_created",
        "agent_rate_limits",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_rate_limit_created", table_name="agent_rate_limits")
    op.drop_index("idx_rate_limit_session_time", table_name="agent_rate_limits")
    op.drop_table("agent_rate_limits")

    op.drop_index("idx_conv_circuit", table_name="conversation_messages")
    op.drop_index("idx_conv_thread", table_name="conversation_messages")
    op.drop_table("conversation_messages")
