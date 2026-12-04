"""Add user onboarding completion flag with TRUE backfill for existing accounts.

Revision ID: 0008_user_onboarding
Revises: 0007_auth_users_and_projects
Create Date: 2026-12-05
"""

from alembic import op
import sqlalchemy as sa

revision = "0008_user_onboarding"
down_revision = "0007_auth_users_and_projects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "has_completed_onboarding",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )

    users_table = sa.table(
        "users",
        sa.column("has_completed_onboarding", sa.Boolean()),
    )
    op.execute(users_table.update().values(has_completed_onboarding=True))

    # Set server default to FALSE so newly created accounts begin with onboarding incomplete.
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "has_completed_onboarding",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("has_completed_onboarding")
