"""Add admin customer activity and lead-management metadata."""

from alembic import op
import sqlalchemy as sa


revision = "crm002"
down_revision = "ads002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("enquiries") as batch:
        batch.add_column(
            sa.Column(
                "admin_lead_status",
                sa.String(length=30),
                nullable=False,
                server_default="new",
            )
        )
        batch.add_column(
            sa.Column(
                "admin_priority",
                sa.String(length=20),
                nullable=False,
                server_default="normal",
            )
        )
        batch.add_column(
            sa.Column(
                "admin_assigned_user_id",
                sa.String(length=36),
                sa.ForeignKey(
                    "users.id",
                    ondelete="SET NULL",
                    name="fk_enquiries_admin_assigned_user_id",
                ),
                nullable=True,
            )
        )
        batch.create_index(
            "ix_enquiries_admin_pipeline",
            ["admin_lead_status", "admin_priority", "created_at"],
        )
    op.execute(
        sa.text(
            "UPDATE enquiries SET admin_lead_status = CASE status "
            "WHEN 'delivered_to_seller' THEN 'contact_pending' "
            "WHEN 'viewed' THEN 'contact_pending' "
            "WHEN 'contacted' THEN 'contacted' "
            "WHEN 'quotation_sent' THEN 'quotation_received' "
            "WHEN 'negotiation' THEN 'negotiation' "
            "WHEN 'converted_externally' THEN 'converted' "
            "WHEN 'closed' THEN 'closed' "
            "WHEN 'cancelled' THEN 'closed' "
            "WHEN 'spam' THEN 'closed' "
            "ELSE 'new' END"
        )
    )

    op.create_table(
        "customer_activities",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "customer_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_admin_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_admin_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "enquiry_id",
            sa.String(length=36),
            sa.ForeignKey("enquiries.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "order_id",
            sa.String(length=36),
            sa.ForeignKey("orders.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("activity_type", sa.String(length=30), nullable=False),
        sa.Column("summary", sa.String(length=200), nullable=False),
        sa.Column("details", sa.Text(), nullable=False, server_default=""),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_customer_activities_user_created",
        "customer_activities",
        ["customer_user_id", "created_at"],
    )
    op.create_index(
        "ix_customer_activities_assignee_due",
        "customer_activities",
        ["assigned_admin_id", "due_at"],
    )
    op.create_index(
        "ix_customer_activities_enquiry",
        "customer_activities",
        ["enquiry_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_customer_activities_enquiry", table_name="customer_activities")
    op.drop_index("ix_customer_activities_assignee_due", table_name="customer_activities")
    op.drop_index("ix_customer_activities_user_created", table_name="customer_activities")
    op.drop_table("customer_activities")
    with op.batch_alter_table("enquiries") as batch:
        batch.drop_index("ix_enquiries_admin_pipeline")
        batch.drop_column("admin_assigned_user_id")
        batch.drop_column("admin_priority")
        batch.drop_column("admin_lead_status")
