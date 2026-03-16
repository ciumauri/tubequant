"""Add optimizer_channel_ids to user_launches (canais selecionados para otimização por lançamento).

Revision ID: 040_optimizer_channels
Revises: 039_image_generation_tasks
Create Date: 2026-03-16

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "040_optimizer_channels"
down_revision = "039_image_generation_tasks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_launches",
        sa.Column("optimizer_channel_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("user_launches", "optimizer_channel_ids")
