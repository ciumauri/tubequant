"""Canal de checkout e id da sessão Stripe Checkout no histórico.

Revision ID: 052_billing_checkout_channel
Revises: 051_platform_plan_prices
Create Date: 2026-05-02

"""

from alembic import op
import sqlalchemy as sa

revision = "052_billing_checkout_channel"
down_revision = "051_platform_plan_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "billing_checkout_sessions",
        sa.Column("checkout_channel", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "billing_checkout_sessions",
        sa.Column("stripe_checkout_session_id", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "ix_billing_checkout_sessions_stripe_cs",
        "billing_checkout_sessions",
        ["stripe_checkout_session_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_billing_checkout_sessions_stripe_cs", table_name="billing_checkout_sessions")
    op.drop_column("billing_checkout_sessions", "stripe_checkout_session_id")
    op.drop_column("billing_checkout_sessions", "checkout_channel")
