"""Niche intelligence (rpm_benchmark, example_channels, optimization_rules) and user_launch_progress

Revision ID: 019_niche_launch
Revises: c8a76b5444fe
Create Date: 2026-02-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '019_niche_launch'
down_revision: Union[str, None] = '3fe5e096762c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('niches', sa.Column('rpm_benchmark', sa.Float(), nullable=True))
    op.add_column('niches', sa.Column('example_channels', sa.Text(), nullable=True))
    op.add_column('niches', sa.Column('optimization_rules', sa.Text(), nullable=True))

    op.create_table(
        'user_launch_progress',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('task_id', sa.String(64), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'task_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    )
    op.create_index('ix_user_launch_progress_user_id', 'user_launch_progress', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_user_launch_progress_user_id', table_name='user_launch_progress')
    op.drop_table('user_launch_progress')
    op.drop_column('niches', 'optimization_rules')
    op.drop_column('niches', 'example_channels')
    op.drop_column('niches', 'rpm_benchmark')
