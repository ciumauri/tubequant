"""Tabela video_render_stitch_tasks — jobs de colagem FFmpeg (timeline por beat).

Revision ID: 055_video_render_stitch_tasks
Revises: 054_narr_task_result_payload
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "055_video_render_stitch_tasks"
down_revision = "054_narr_task_result_payload"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "video_render_stitch_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("current_step", sa.String(length=200), nullable=True),
        sa.Column("request_payload_json", sa.Text(), nullable=True),
        sa.Column("result_video_path", sa.String(length=500), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_video_render_stitch_tasks_user_id"),
        "video_render_stitch_tasks",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_video_render_stitch_tasks_status"),
        "video_render_stitch_tasks",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_video_render_stitch_tasks_status"), table_name="video_render_stitch_tasks")
    op.drop_index(op.f("ix_video_render_stitch_tasks_user_id"), table_name="video_render_stitch_tasks")
    op.drop_table("video_render_stitch_tasks")
