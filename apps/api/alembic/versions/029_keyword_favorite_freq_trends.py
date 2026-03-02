"""029 keyword favorite frequency and trends_score

Revision ID: 029_keyword_favorite_freq_trends
Revises: 028_outlier_favorite_metadata
Create Date: 2026-02-26
"""
from alembic import op
import sqlalchemy as sa

revision = '029_keyword_favorite_freq_trends'
down_revision = '028_outlier_favorite_metadata'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user_launch_keyword_favorites', sa.Column('frequency', sa.Integer(), nullable=True))
    op.add_column('user_launch_keyword_favorites', sa.Column('trends_score', sa.Integer(), nullable=True))


def downgrade():
    op.drop_column('user_launch_keyword_favorites', 'trends_score')
    op.drop_column('user_launch_keyword_favorites', 'frequency')
