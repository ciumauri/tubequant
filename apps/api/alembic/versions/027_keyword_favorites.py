"""027 keyword favorites

Revision ID: 027_keyword_favorites
Revises: 026_launch_slots
Create Date: 2026-02-26
"""
from alembic import op
import sqlalchemy as sa

revision = '027_keyword_favorites'
down_revision = '026_launch_slots'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_launch_keyword_favorites',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('launch_id', sa.UUID(), nullable=False),
        sa.Column('keyword', sa.String(255), nullable=False),
        sa.Column('volume_score', sa.Integer(), nullable=True),
        sa.Column('trend', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['launch_id'], ['user_launches.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'launch_id', 'keyword', name='uq_user_launch_keyword'),
    )
    op.create_index('ix_user_launch_keyword_favorites_user_id', 'user_launch_keyword_favorites', ['user_id'])
    op.create_index('ix_user_launch_keyword_favorites_launch_id', 'user_launch_keyword_favorites', ['launch_id'])


def downgrade():
    op.drop_index('ix_user_launch_keyword_favorites_launch_id', table_name='user_launch_keyword_favorites')
    op.drop_index('ix_user_launch_keyword_favorites_user_id', table_name='user_launch_keyword_favorites')
    op.drop_table('user_launch_keyword_favorites')
