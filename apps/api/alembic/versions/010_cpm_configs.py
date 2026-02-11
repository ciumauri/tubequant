"""Add CPM configs and country info tables

Revision ID: 010_cpm_configs
Revises: 009_add_youtube_cache
Create Date: 2026-02-09 23:41:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '010_cpm_configs'
down_revision = '009_add_youtube_cache'
branch_labels = None
depends_on = None


def upgrade():
    # Create cpm_configs table
    op.create_table(
        'cpm_configs',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('niche', sa.String(), nullable=False),
        sa.Column('country_code', sa.String(length=2), nullable=False),
        sa.Column('cpm_min', sa.Float(), nullable=False),
        sa.Column('cpm_max', sa.Float(), nullable=False),
        sa.Column('cpm_avg', sa.Float(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('source', sa.String(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cpm_configs_country_code'), 'cpm_configs', ['country_code'], unique=False)
    op.create_index(op.f('ix_cpm_configs_niche'), 'cpm_configs', ['niche'], unique=False)

    # Create country_infos table
    op.create_table(
        'country_infos',
        sa.Column('country_code', sa.String(length=2), nullable=False),
        sa.Column('country_name', sa.String(), nullable=False),
        sa.Column('region', sa.String(), nullable=True),
        sa.Column('economic_tier', sa.String(), nullable=True),
        sa.Column('avg_cpm_multiplier', sa.Float(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('country_code')
    )


def downgrade():
    op.drop_table('country_infos')
    op.drop_index(op.f('ix_cpm_configs_niche'), table_name='cpm_configs')
    op.drop_index(op.f('ix_cpm_configs_country_code'), table_name='cpm_configs')
    op.drop_table('cpm_configs')
