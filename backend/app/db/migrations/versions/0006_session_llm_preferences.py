"""Persist per-session LLM provider & model preferences on user_sessions.

Revision ID: 0006_session_llm_preferences
Revises: 0005_phase6_production
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_session_llm_preferences"
down_revision = "0005_phase6_production"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_sessions", sa.Column("llm_provider", sa.String(), nullable=True))
    op.add_column("user_sessions", sa.Column("llm_model", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.drop_column("llm_model")
        batch_op.drop_column("llm_provider")
