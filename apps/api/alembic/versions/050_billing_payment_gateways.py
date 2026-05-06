"""Gateways de pagamento (Stripe, Mercado Pago, encaminhamento) e sessões de billing.

Revision ID: 050_billing_payment_gateways
Revises: 049_scraped_assets
Create Date: 2026-04-28

"""
from alembic import op
import sqlalchemy as sa

revision = "050_billing_payment_gateways"
down_revision = "049_scraped_assets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_stripe_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("stripe_mode", sa.String(length=8), nullable=False, server_default="test"),
        sa.Column("stripe_live_publishable_key", sa.Text(), nullable=True),
        sa.Column("stripe_live_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("stripe_live_webhook_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("stripe_test_publishable_key", sa.Text(), nullable=True),
        sa.Column("stripe_test_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("stripe_test_webhook_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("commission_tiers_json", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "platform_mercado_pago_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mp_mode", sa.String(length=12), nullable=False, server_default="test"),
        sa.Column("production_public_key", sa.Text(), nullable=True),
        sa.Column("production_access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("production_webhook_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("test_public_key", sa.Text(), nullable=True),
        sa.Column("test_access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("test_webhook_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "platform_payment_routing",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pix_provider", sa.String(length=20), nullable=False, server_default="mercado_pago"),
        sa.Column("card_provider", sa.String(length=20), nullable=False, server_default="stripe"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "billing_checkout_sessions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("plan_name", sa.String(length=32), nullable=False),
        sa.Column("expected_amount_brl", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("mercado_pago_payment_id", sa.String(length=32), nullable=True),
        sa.Column("stripe_payment_intent_id", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("billing_checkout_sessions")
    op.drop_table("platform_payment_routing")
    op.drop_table("platform_mercado_pago_settings")
    op.drop_table("platform_stripe_settings")
