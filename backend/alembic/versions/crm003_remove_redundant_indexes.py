"""Remove lookup indexes already covered by unique constraints.

Revision ID: crm003
Revises: crm002
"""
from typing import Sequence, Union

from alembic import op


revision: str = "crm003"
down_revision: Union[str, None] = "crm002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_enquiry_handoffs_token", table_name="enquiry_handoffs")
    op.drop_index("ix_orders_number", table_name="orders")
    op.drop_index("ix_orders_public_token", table_name="orders")
    op.drop_index("ix_requirements_number", table_name="requirements")
    op.drop_index("ix_seller_websites_seller_id", table_name="seller_websites")
    op.drop_index("ix_seller_websites_slug", table_name="seller_websites")


def downgrade() -> None:
    op.create_index("ix_enquiry_handoffs_token", "enquiry_handoffs", ["token"])
    op.create_index("ix_orders_number", "orders", ["number"])
    op.create_index("ix_orders_public_token", "orders", ["public_token"])
    op.create_index("ix_requirements_number", "requirements", ["number"])
    op.create_index("ix_seller_websites_seller_id", "seller_websites", ["seller_id"])
    op.create_index("ix_seller_websites_slug", "seller_websites", ["slug"])
