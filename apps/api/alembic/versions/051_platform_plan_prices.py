"""Preços dos planos (admin-editável).

Revision ID: 051_platform_plan_prices
Revises: 050_billing_payment_gateways
Create Date: 2026-05-01

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision = "051_platform_plan_prices"
down_revision = "050_billing_payment_gateways"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_plan_prices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("starter_price_brl", sa.Numeric(12, 2), nullable=False),
        sa.Column("creator_price_brl", sa.Numeric(12, 2), nullable=False),
        sa.Column("pro_price_brl", sa.Numeric(12, 2), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        text(
            "INSERT INTO platform_plan_prices (id, starter_price_brl, creator_price_brl, pro_price_brl) "
            "VALUES (1, 47.00, 97.00, 197.00)"
        )
    )


def downgrade() -> None:
    op.drop_table("platform_plan_prices")
