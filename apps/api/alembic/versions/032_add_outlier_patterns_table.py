"""Add outlier patterns table

Revision ID: 032_add_outlier_patterns_table
Revises: 031_target_market_br_global
Create Date: 2026-03-23 21:12:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '032_add_outlier_patterns_table'
down_revision = '031_target_market_br_global'
branch_labels = None
depends_on = None


def upgrade():
    # Create outlier_patterns table
    op.create_table(
        'outlier_patterns',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.String(length=255), nullable=False),
        sa.Column('niche_original', sa.String(length=100), nullable=False),
        sa.Column('structure_neutral', sa.Text(), nullable=False),
        sa.Column('logical_flow', sa.String(length=1000), nullable=True),
        sa.Column('word_count', sa.Integer(), nullable=False),
        sa.Column('performance_score', sa.Float(), nullable=True, default=0.0),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id')
    )
    
    # Create indexes for performance
    op.create_index('ix_outlier_patterns_niche_original', 'outlier_patterns', ['niche_original'])
    op.create_index('ix_outlier_patterns_performance_score', 'outlier_patterns', ['performance_score'])
    op.create_index('ix_outlier_patterns_word_count', 'outlier_patterns', ['word_count'])
    op.create_index('ix_outlier_patterns_created_at', 'outlier_patterns', ['created_at'])


def downgrade():
    # Drop indexes
    op.drop_index('ix_outlier_patterns_created_at', table_name='outlier_patterns')
    op.drop_index('ix_outlier_patterns_word_count', table_name='outlier_patterns')
    op.drop_index('ix_outlier_patterns_performance_score', table_name='outlier_patterns')
    op.drop_index('ix_outlier_patterns_niche_original', table_name='outlier_patterns')
    
    # Drop table
    op.drop_table('outlier_patterns')
