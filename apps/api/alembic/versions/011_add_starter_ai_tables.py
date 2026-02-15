"""Add Starter AI tables: niches, subniches, scores, formats and content plans

Revision ID: 011_add_starter_ai_tables
Revises: 010_cpm_configs
Create Date: 2026-02-12 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '011_add_starter_ai_tables'
down_revision = '010_cpm_configs'
branch_labels = None
depends_on = None


def upgrade():
    # Create niches table
    op.create_table(
        'niches',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )

    # Create subniches table
    op.create_table(
        'subniches',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('niche_id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('niche_id', 'name', name='uq_niche_subniche_name')
    )
    op.create_index('ix_subniches_niche_id', 'subniches', ['niche_id'], unique=False)

    # Create niche_scores table
    op.create_table(
        'niche_scores',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('niche_id', sa.BigInteger(), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('competition_score', sa.Float(), nullable=False),
        sa.Column('growth_score', sa.Float(), nullable=False),
        sa.Column('monetization_score', sa.Float(), nullable=False),
        sa.Column('outlier_rate', sa.Float(), nullable=False, default=0.0),
        sa.Column('avg_vph', sa.Float(), nullable=False, default=0.0),
        sa.Column('calculated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_niche_scores_niche_id', 'niche_scores', ['niche_id'], unique=False)

    # Create subniche_scores table
    op.create_table(
        'subniche_scores',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('subniche_id', sa.BigInteger(), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('competition_score', sa.Float(), nullable=False),
        sa.Column('growth_score', sa.Float(), nullable=False),
        sa.Column('monetization_score', sa.Float(), nullable=False),
        sa.Column('outlier_rate', sa.Float(), nullable=False, default=0.0),
        sa.Column('avg_vph', sa.Float(), nullable=False, default=0.0),
        sa.Column('calculated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subniche_id'], ['subniches.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_subniche_scores_subniche_id', 'subniche_scores', ['subniche_id'], unique=False)

    # Create video_formats table
    op.create_table(
        'video_formats',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('subniche_id', sa.BigInteger(), nullable=True),
        sa.Column('niche_id', sa.BigInteger(), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('hook_template', sa.Text(), nullable=True),
        sa.Column('structure_json', sa.Text(), nullable=True),
        sa.Column('recommended_duration_seconds', sa.BigInteger(), nullable=True),
        sa.Column('thumbnail_rules', sa.Text(), nullable=True),
        sa.Column('cta_template', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subniche_id'], ['subniches.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_video_formats_niche_id', 'video_formats', ['niche_id'], unique=False)
    op.create_index('ix_video_formats_subniche_id', 'video_formats', ['subniche_id'], unique=False)

    # Create content_plans table
    op.create_table(
        'content_plans',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('niche_id', sa.BigInteger(), nullable=False),
        sa.Column('subniche_id', sa.BigInteger(), nullable=True),
        sa.Column('period_days', sa.BigInteger(), nullable=False, default=7),
        sa.Column('plan_json', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subniche_id'], ['subniches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_content_plans_user_id', 'content_plans', ['user_id'], unique=False)
    op.create_index('ix_content_plans_niche_id', 'content_plans', ['niche_id'], unique=False)
    op.create_index('ix_content_plans_subniche_id', 'content_plans', ['subniche_id'], unique=False)

    # Create user_progress table
    op.create_table(
        'user_progress',
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False, autoincrement=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('step', sa.String(length=255), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, default='pending'),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False, onupdate=sa.text('now()')),
        sa.ForeignKeyConstraint(['plan_id'], ['content_plans.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'plan_id', 'step', name='uq_user_plan_step')
    )
    op.create_index('ix_user_progress_user_id', 'user_progress', ['user_id'], unique=False)
    op.create_index('ix_user_progress_plan_id', 'user_progress', ['plan_id'], unique=False)


def downgrade():
    op.drop_index('ix_user_progress_plan_id', table_name='user_progress')
    op.drop_index('ix_user_progress_user_id', table_name='user_progress')
    op.drop_table('user_progress')
    
    op.drop_index('ix_content_plans_subniche_id', table_name='content_plans')
    op.drop_index('ix_content_plans_niche_id', table_name='content_plans')
    op.drop_index('ix_content_plans_user_id', table_name='content_plans')
    op.drop_table('content_plans')
    
    op.drop_index('ix_video_formats_subniche_id', table_name='video_formats')
    op.drop_index('ix_video_formats_niche_id', table_name='video_formats')
    op.drop_table('video_formats')
    
    op.drop_index('ix_subniche_scores_subniche_id', table_name='subniche_scores')
    op.drop_table('subniche_scores')
    
    op.drop_index('ix_niche_scores_niche_id', table_name='niche_scores')
    op.drop_table('niche_scores')
    
    op.drop_index('ix_subniches_niche_id', table_name='subniches')
    op.drop_table('subniches')
    
    op.drop_table('niches')
