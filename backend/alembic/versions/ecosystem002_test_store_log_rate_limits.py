"""Add shared Test Store log rate-limit counters.

Revision ID: ecosystem002
Revises: ecosystem001
"""
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "ecosystem002"
down_revision: Union[str, None] = "ecosystem001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "developer_test_store_log_rate_limits",
        sa.Column(
            "test_store_id",
            sa.String(36),
            sa.ForeignKey("developer_test_stores.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("window_start", sa.Integer(), primary_key=True),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("developer_test_store_log_rate_limits")
