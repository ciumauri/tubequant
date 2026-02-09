"""Add youtube_cache table

Revision ID: add_youtube_cache
Revises: 
Create Date: 2026-02-09 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_youtube_cache'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create youtube_cache table
    op.create_table(
        'youtube_cache',
        sa.Column('channel_id', sa.String(length=255), nullable=False),
        sa.Column('data', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('channel_id')
    )
    
    # Create index for performance
    op.create_index('idx_youtube_cache_channel_id', 'youtube_cache', ['channel_id'])
    op.create_index('idx_youtube_cache_created_at', 'youtube_cache', ['created_at'])


def downgrade() -> None:
    # Drop youtube_cache table
    op.drop_index('idx_youtube_cache_created_at', table_name='youtube_cache')
    op.drop_index('idx_youtube_cache_channel_id', table_name='youtube_cache')
    op.drop_table('youtube_cache')
