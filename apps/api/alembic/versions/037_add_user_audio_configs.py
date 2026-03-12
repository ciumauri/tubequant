"""Add user_audio_configs table for TTS BYOK (multiple keys per provider).

Revision ID: 037_user_audio_configs
Revises: 036_sidebar_english_ids
Create Date: 2026-03-12

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "037_user_audio_configs"
down_revision = "036_sidebar_english_ids"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_audio_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", sa.String(50), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=True),
        sa.Column("credentials_encrypted", sa.Text(), nullable=False),
        sa.Column("voice_id", sa.String(100), nullable=True),
        sa.Column("voice_settings", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True, default=True),
        sa.Column("custom_settings", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_user_audio_configs_user_id"), "user_audio_configs", ["user_id"], unique=False)
    op.create_index(op.f("ix_user_audio_configs_provider_id"), "user_audio_configs", ["provider_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_user_audio_configs_provider_id"), table_name="user_audio_configs")
    op.drop_index(op.f("ix_user_audio_configs_user_id"), table_name="user_audio_configs")
    op.drop_table("user_audio_configs")
