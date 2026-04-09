"""Add video_generation_tasks table for async video generation from JSON.

Revision ID: 041_video_generation_tasks
Revises: 040_optimizer_channels
Create Date: 2026-03-16

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "041_video_generation_tasks"
down_revision = "040_optimizer_channels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "video_generation_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_step", sa.String(200), nullable=True),
        sa.Column("output_files", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_video_generation_tasks_user_id"), "video_generation_tasks", ["user_id"], unique=False)
    op.create_index(op.f("ix_video_generation_tasks_status"), "video_generation_tasks", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_video_generation_tasks_status"), table_name="video_generation_tasks")
    op.drop_index(op.f("ix_video_generation_tasks_user_id"), table_name="video_generation_tasks")
    op.drop_table("video_generation_tasks")
