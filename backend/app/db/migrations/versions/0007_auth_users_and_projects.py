"""Add user accounts, email verification tokens, Google identity, and user-scoped projects.

Revision ID: 0007_auth_users_and_projects
Revises: 0006_session_llm_preferences
Create Date: 2026-12-05
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_auth_users_and_projects"
down_revision = "0006_session_llm_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=True),
        sa.Column("auth_provider", sa.String(), nullable=False, server_default="email"),
        sa.Column("google_sub", sa.String(), nullable=True),
        sa.Column("avatar_url", sa.String(), nullable=True),
        sa.Column("is_email_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("verified_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True)

    op.create_table(
        "email_verification_tokens",
        sa.Column("token_id", sa.String(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.String(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("code_hash", sa.String(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_email_verification_tokens_user_id", "email_verification_tokens", ["user_id"])
    op.create_index("ix_email_verification_tokens_email", "email_verification_tokens", ["email"])
    op.create_index("ix_email_verification_tokens_token_hash", "email_verification_tokens", ["token_hash"], unique=True)

    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("owner_user_id", sa.String(), nullable=True))
        batch_op.create_foreign_key(
            "fk_projects_owner_user",
            "users",
            ["owner_user_id"],
            ["user_id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("idx_projects_owner_user", ["owner_user_id"])

    with op.batch_alter_table("circuits") as batch_op:
        batch_op.add_column(sa.Column("owner_user_id", sa.String(), nullable=True))
        batch_op.create_foreign_key(
            "fk_circuits_owner_user",
            "users",
            ["owner_user_id"],
            ["user_id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("idx_circuits_owner_user", ["owner_user_id"])

    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.String(), nullable=True))
        batch_op.create_foreign_key(
            "fk_user_sessions_user",
            "users",
            ["user_id"],
            ["user_id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("idx_user_sessions_user_id", ["user_id"])


def downgrade() -> None:
    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.drop_index("idx_user_sessions_user_id")
        batch_op.drop_constraint("fk_user_sessions_user", type_="foreignkey")
        batch_op.drop_column("user_id")

    with op.batch_alter_table("circuits") as batch_op:
        batch_op.drop_index("idx_circuits_owner_user")
        batch_op.drop_constraint("fk_circuits_owner_user", type_="foreignkey")
        batch_op.drop_column("owner_user_id")

    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_index("idx_projects_owner_user")
        batch_op.drop_constraint("fk_projects_owner_user", type_="foreignkey")
        batch_op.drop_column("owner_user_id")
        batch_op.drop_column("description")

    op.drop_index("ix_email_verification_tokens_token_hash", table_name="email_verification_tokens")
    op.drop_index("ix_email_verification_tokens_email", table_name="email_verification_tokens")
    op.drop_index("ix_email_verification_tokens_user_id", table_name="email_verification_tokens")
    op.drop_table("email_verification_tokens")

    op.drop_index("ix_users_google_sub", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
