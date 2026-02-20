"""add_hybrid_config_table

Revision ID: 017_add_hybrid_config_table
Revises: 016_subscription_trial
Create Date: 2026-02-16 10:20:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '017_add_hybrid_config_table'
down_revision = '016_subscription_trial'
branch_labels = None
depends_on = None


def upgrade():
    # Create hybrid_config table
    op.create_table('hybrid_config',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('config_json', sa.Text(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_hybrid_config_user_id'), 'hybrid_config', ['user_id'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_hybrid_config_user_id'), table_name='hybrid_config')
    op.drop_table('hybrid_config')
