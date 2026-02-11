"""Add is_short column to videos table

Revision ID: 007
Revises: 006
Create Date: 2025-02-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '007'
down_revision: Union[str, None] = '006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add is_short column to videos table
    op.add_column('videos', sa.Column('is_short', sa.Boolean(), nullable=False, server_default='false'))
    
    # Create index for efficient querying
    op.create_index('ix_videos_is_short', 'videos', ['is_short'])


def downgrade() -> None:
    # Remove index first
    op.drop_index('ix_videos_is_short', table_name='videos')
    
    # Remove column
    op.drop_column('videos', 'is_short')
