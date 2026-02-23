"""user_video_ideas: ideias de vídeo geradas uma a uma por IA.

Revision ID: 023_video_ideas
Revises: 022_launch_state_niche
Create Date: 2026-02-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '023_video_ideas'
down_revision: Union[str, None] = '022_launch_state_niche'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'user_video_ideas',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('niche_id', sa.BigInteger(), nullable=True),
        sa.Column('subniche_id', sa.BigInteger(), nullable=True),
        sa.Column('selected_for_day', sa.SmallInteger(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subniche_id'], ['subniches.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_user_video_ideas_user_id', 'user_video_ideas', ['user_id'], unique=False)
    op.create_index('ix_user_video_ideas_niche_id', 'user_video_ideas', ['niche_id'], unique=False)
    op.create_index('ix_user_video_ideas_subniche_id', 'user_video_ideas', ['subniche_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_user_video_ideas_subniche_id', table_name='user_video_ideas')
    op.drop_index('ix_user_video_ideas_niche_id', table_name='user_video_ideas')
    op.drop_index('ix_user_video_ideas_user_id', table_name='user_video_ideas')
    op.drop_table('user_video_ideas')
