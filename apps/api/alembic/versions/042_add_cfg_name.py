"""Add cfg_name to llm_configs

Revision ID: 042_add_cfg_name
Revises: 041_video_generation_tasks
Create Date: 2026-03-22 17:41:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '042_add_cfg_name'
down_revision = '041_video_generation_tasks'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add cfg_name column to llm_configs if it doesn't exist
    op.add_column('llm_configs', sa.Column('cfg_name', sa.String(length=255), nullable=True))


def downgrade() -> None:
    # Remove cfg_name column from llm_configs
    op.drop_column('llm_configs', 'cfg_name')
