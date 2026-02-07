"""Add is_deleted and deleted_at columns to channels table

Revision ID: 008
Revises: 007
Create Date: 2025-02-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '008'
down_revision: Union[str, None] = '007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add is_deleted column
    op.add_column('channels', sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'))
    
    # Add deleted_at column
    op.add_column('channels', sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    
    # Create index for efficient querying of deleted channels
    op.create_index('ix_channels_is_deleted', 'channels', ['is_deleted'])


def downgrade() -> None:
    # Remove index
    op.drop_index('ix_channels_is_deleted', table_name='channels')
    
    # Remove columns
    op.drop_column('channels', 'deleted_at')
    op.drop_column('channels', 'is_deleted')
