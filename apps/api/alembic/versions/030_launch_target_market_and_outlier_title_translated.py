"""Launch target_market/script_locale and outlier title_translated.

Revision ID: 030_target_market
Revises: 029_keyword_favorite_freq_trends
Create Date: 2026-03-04

"""
from alembic import op
import sqlalchemy as sa

revision = "030_target_market"
down_revision = "029_keyword_favorite_freq_trends"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_launches",
        sa.Column("target_market", sa.String(20), nullable=False, server_default="national"),
    )
    op.add_column(
        "user_launches",
        sa.Column("script_locale", sa.String(10), nullable=False, server_default="pt-BR"),
    )
    op.add_column(
        "user_launch_outlier_favorites",
        sa.Column("title_translated", sa.String(500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("user_launch_outlier_favorites", "title_translated")
    op.drop_column("user_launches", "script_locale")
    op.drop_column("user_launches", "target_market")
