"""Add LLM configs and usage tables

Revision ID: 018_add_llm_configs
Revises: 017_add_hybrid_config_table
Create Date: 2026-02-17 23:15:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '018_add_llm_configs'
down_revision = '017_add_hybrid_config_table'
branch_labels = None
depends_on = None


def upgrade():
    # Create llm_providers table
    op.create_table('llm_providers',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('display_name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('base_url', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True, default=True),
        sa.Column('requires_api_key', sa.Boolean(), nullable=True, default=True),
        sa.Column('supported_models', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('pricing_info', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('rate_limits', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_index(op.f('ix_llm_providers_id'), 'llm_providers', ['id'], unique=False)

    # Create user_llm_configs table
    op.create_table('user_llm_configs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('api_key', sa.Text(), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=True, default=True),
        sa.Column('custom_settings', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('usage_stats', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['provider_id'], ['llm_providers.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_user_llm_configs_id'), 'user_llm_configs', ['id'], unique=False)
    op.create_index(op.f('ix_user_llm_configs_user_id'), 'user_llm_configs', ['user_id'], unique=False)

    # Create llm_usage_logs table
    op.create_table('llm_usage_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('provider_name', sa.String(length=50), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('tokens_used', sa.Integer(), nullable=True, default=0),
        sa.Column('prompt_tokens', sa.Integer(), nullable=True, default=0),
        sa.Column('completion_tokens', sa.Integer(), nullable=True, default=0),
        sa.Column('cost_usd', sa.String(length=20), nullable=True),
        sa.Column('request_type', sa.String(length=50), nullable=True),
        sa.Column('response_time_ms', sa.Integer(), nullable=True),
        sa.Column('success', sa.Boolean(), nullable=True, default=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('request_metadata', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_llm_usage_logs_id'), 'llm_usage_logs', ['id'], unique=False)
    op.create_index(op.f('ix_llm_usage_logs_user_id'), 'llm_usage_logs', ['user_id'], unique=False)

    # Insert default providers
    op.execute("""
        INSERT INTO llm_providers (id, name, display_name, description, base_url, is_active, requires_api_key, supported_models, pricing_info, rate_limits) VALUES
        (gen_random_uuid(), 'openai', 'OpenAI', 'OpenAI GPT models', NULL, true, true, 
         '["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo"]',
         '{"gpt-4": 0.09, "gpt-4-turbo": 0.03, "gpt-3.5-turbo": 0.002}',
         '{"rpm": 3500, "tpm": 90000}'),
        
        (gen_random_uuid(), 'gemini', 'Google Gemini', 'Google Gemini AI models', 'https://generativelanguage.googleapis.com', true, true,
         '["gemini-1.5-pro", "gemini-1.0-pro", "gemini-pro-vision"]',
         '{"gemini-1.5-pro": 0.0035, "gemini-1.0-pro": 0.0005, "gemini-pro-vision": 0.0025}',
         '{"rpm": 60, "tpm": 32000}'),
        
        (gen_random_uuid(), 'groq', 'Groq', 'Groq fast inference', 'https://api.groq.com/openai/v1', true, true,
         '["llama3-70b-8192", "llama3-8b-8192", "mixtral-8x7b-32768"]',
         '{"llama3-70b-8192": 0.0006, "llama3-8b-8192": 0.00005, "mixtral-8x7b-32768": 0.0003}',
         '{"rpm": 30, "tpm": 14400}'),
        
        (gen_random_uuid(), 'anthropic', 'Anthropic Claude', 'Anthropic Claude models', 'https://api.anthropic.com', true, true,
         '["claude-3-opus-20240229", "claude-3-sonnet-20240229", "claude-3-haiku-20240307"]',
         '{"claude-3-opus-20240229": 0.075, "claude-3-sonnet-20240229": 0.015, "claude-3-haiku-20240307": 0.00025}',
         '{"rpm": 5, "tpm": 40000}')
    """)


def downgrade():
    # Drop tables
    op.drop_index(op.f('ix_llm_usage_logs_user_id'), table_name='llm_usage_logs')
    op.drop_index(op.f('ix_llm_usage_logs_id'), table_name='llm_usage_logs')
    op.drop_table('llm_usage_logs')
    
    op.drop_index(op.f('ix_user_llm_configs_user_id'), table_name='user_llm_configs')
    op.drop_index(op.f('ix_user_llm_configs_id'), table_name='user_llm_configs')
    op.drop_table('user_llm_configs')
    
    op.drop_index(op.f('ix_llm_providers_id'), table_name='llm_providers')
    op.drop_table('llm_providers')
