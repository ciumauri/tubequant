"""Add image_generation_tasks table for async thumbnail/image generation.

Revision ID: 039_image_generation_tasks
Revises: 038_narration_tasks
Create Date: 2026-03-13

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "039_image_generation_tasks"
down_revision = "038_narration_tasks"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "image_generation_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_step", sa.String(200), nullable=True),
        sa.Column("result_image_url", sa.Text(), nullable=True),
        sa.Column("result_download_url", sa.String(500), nullable=True),
        sa.Column("result_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_image_generation_tasks_user_id"), "image_generation_tasks", ["user_id"], unique=False)
    op.create_index(op.f("ix_image_generation_tasks_task_type"), "image_generation_tasks", ["task_type"], unique=False)
    op.create_index(op.f("ix_image_generation_tasks_status"), "image_generation_tasks", ["status"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_image_generation_tasks_status"), table_name="image_generation_tasks")
    op.drop_index(op.f("ix_image_generation_tasks_task_type"), table_name="image_generation_tasks")
    op.drop_index(op.f("ix_image_generation_tasks_user_id"), table_name="image_generation_tasks")
    op.drop_table("image_generation_tasks")
