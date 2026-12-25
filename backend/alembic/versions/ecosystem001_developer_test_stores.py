"""Additive developer capabilities and isolated test stores.

Revision ID: ecosystem001
Revises: ads002
"""
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "ecosystem001"
down_revision: Union[str, None] = "ads002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("developer_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("UPDATE users SET developer_enabled = TRUE WHERE role = 'developer'")
    op.add_column(
        "apps",
        sa.Column("execution_mode", sa.String(20), nullable=False, server_default="native"),
    )
    op.create_table(
        "developer_test_stores",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("developer_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("app_id", sa.String(36), sa.ForeignKey("apps.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("fixture_data", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("credential_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_reset_at", sa.DateTime(timezone=True)),
        sa.Column("suspended_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_developer_test_stores_owner_created",
        "developer_test_stores",
        ["developer_user_id", "created_at"],
    )
    op.create_table(
        "developer_test_store_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "test_store_id",
            sa.String(36),
            sa.ForeignKey("developer_test_stores.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("level", sa.String(12), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_test_store_logs_store_created",
        "developer_test_store_logs",
        ["test_store_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_test_store_logs_store_created", table_name="developer_test_store_logs")
    op.drop_table("developer_test_store_logs")
    op.drop_index("ix_developer_test_stores_owner_created", table_name="developer_test_stores")
    op.drop_table("developer_test_stores")
    op.drop_column("apps", "execution_mode")
    op.drop_column("users", "developer_enabled")
