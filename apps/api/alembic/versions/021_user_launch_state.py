"""Add user_launch_state: content_plan_id linked to roadmap (Fase 3 = Dias 12-21).

Revision ID: 021_launch_state
Revises: 020_subniche_intel
Create Date: 2026-02-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '021_launch_state'
down_revision: Union[str, None] = '020_subniche_intel'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'user_launch_state',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('content_plan_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('current_day', sa.BigInteger(), nullable=False, server_default='1'),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('user_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['content_plan_id'], ['content_plans.id'], ondelete='SET NULL'),
    )
    op.create_index('ix_user_launch_state_content_plan_id', 'user_launch_state', ['content_plan_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_user_launch_state_content_plan_id', table_name='user_launch_state')
    op.drop_table('user_launch_state')
