"""Add rpm_benchmark and example_channels to subniches for per-subniche intelligence.

Revision ID: 020_subniche_intel
Revises: 019_niche_launch
Create Date: 2026-02-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '020_subniche_intel'
down_revision: Union[str, None] = '019_niche_launch'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('subniches', sa.Column('rpm_benchmark', sa.Float(), nullable=True))
    op.add_column('subniches', sa.Column('example_channels', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('subniches', 'example_channels')
    op.drop_column('subniches', 'rpm_benchmark')
