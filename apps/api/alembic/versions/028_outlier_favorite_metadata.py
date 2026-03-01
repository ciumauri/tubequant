"""028 outlier favorite metadata

Revision ID: 028_outlier_favorite_metadata
Revises: 027_keyword_favorites
Create Date: 2026-02-26
"""
from alembic import op
import sqlalchemy as sa

revision = '028_outlier_favorite_metadata'
down_revision = '027_keyword_favorites'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user_launch_outlier_favorites', sa.Column('title', sa.String(500), nullable=True))
    op.add_column('user_launch_outlier_favorites', sa.Column('thumbnail_url', sa.String(500), nullable=True))
    op.add_column('user_launch_outlier_favorites', sa.Column('channel_title', sa.String(255), nullable=True))
    op.add_column('user_launch_outlier_favorites', sa.Column('view_count_text', sa.String(100), nullable=True))
    op.add_column('user_launch_outlier_favorites', sa.Column('published_time_text', sa.String(100), nullable=True))


def downgrade():
    op.drop_column('user_launch_outlier_favorites', 'published_time_text')
    op.drop_column('user_launch_outlier_favorites', 'view_count_text')
    op.drop_column('user_launch_outlier_favorites', 'channel_title')
    op.drop_column('user_launch_outlier_favorites', 'thumbnail_url')
    op.drop_column('user_launch_outlier_favorites', 'title')
