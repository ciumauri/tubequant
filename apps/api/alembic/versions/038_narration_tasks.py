"""Add narration_tasks table for async TTS generation with progress.

Revision ID: 038_narration_tasks
Revises: 037_user_audio_configs
Create Date: 2026-03-12

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "038_narration_tasks"
down_revision = "037_user_audio_configs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "narration_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("config_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_chunks", sa.Integer(), nullable=True),
        sa.Column("current_step", sa.String(200), nullable=True),
        sa.Column("result_path", sa.String(500), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_narration_tasks_user_id"), "narration_tasks", ["user_id"], unique=False)
    op.create_index(op.f("ix_narration_tasks_status"), "narration_tasks", ["status"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_narration_tasks_status"), table_name="narration_tasks")
    op.drop_index(op.f("ix_narration_tasks_user_id"), table_name="narration_tasks")
    op.drop_table("narration_tasks")
