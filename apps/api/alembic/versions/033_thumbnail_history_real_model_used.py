"""Add real_model_used to thumbnail_history for fallback monitoring (Imagen 4 -> Gemini).

Revision ID: 033_real_model_used
Revises: 032_thumbnail_history
Create Date: 2026-03-05

"""
from alembic import op
import sqlalchemy as sa

revision = "033_real_model_used"
down_revision = "032_thumbnail_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "thumbnail_history",
        sa.Column("real_model_used", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("thumbnail_history", "real_model_used")
