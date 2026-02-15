"""Add subscription_plan and trial_ends_at to users (7 dias grátis Starter).

Revision ID: 016_subscription_trial
Revises: 015_youtube_categories
Create Date: 2026-02-15

Usuários Starter recebem trial_ends_at = created_at + 7 dias no registro.
"""
from alembic import op
import sqlalchemy as sa

revision = "016_subscription_trial"
down_revision = "015_youtube_categories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("subscription_plan", sa.String(length=32), nullable=False, server_default="starter"),
    )
    op.add_column(
        "users",
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "trial_ends_at")
    op.drop_column("users", "subscription_plan")
