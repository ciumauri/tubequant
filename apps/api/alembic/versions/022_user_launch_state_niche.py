"""Add niche_id and subniche_id to user_launch_state (choice from wizard without plan).

Revision ID: 022_launch_state_niche
Revises: 021_launch_state
Create Date: 2026-02-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '022_launch_state_niche'
down_revision: Union[str, None] = '021_launch_state'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('user_launch_state', sa.Column('niche_id', sa.BigInteger(), nullable=True))
    op.add_column('user_launch_state', sa.Column('subniche_id', sa.BigInteger(), nullable=True))
    op.create_index('ix_user_launch_state_niche_id', 'user_launch_state', ['niche_id'], unique=False)
    op.create_index('ix_user_launch_state_subniche_id', 'user_launch_state', ['subniche_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_user_launch_state_subniche_id', table_name='user_launch_state')
    op.drop_index('ix_user_launch_state_niche_id', table_name='user_launch_state')
    op.drop_column('user_launch_state', 'subniche_id')
    op.drop_column('user_launch_state', 'niche_id')
