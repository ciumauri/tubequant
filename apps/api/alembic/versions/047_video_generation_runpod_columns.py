"""Video generation: RunPod job/pod tracking columns.

Revision ID: 047_vidgen_runpod_cols (≤32 chars: alembic_version.version_num)
Revises: 046_user_llm_config_sort_order
Create Date: 2026-04-07

"""
from alembic import op
import sqlalchemy as sa

revision = "047_vidgen_runpod_cols"
down_revision = "046_user_llm_config_sort_order"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "video_generation_tasks",
        sa.Column("external_job_id", sa.String(128), nullable=True),
    )
    op.add_column(
        "video_generation_tasks",
        sa.Column("runpod_pod_id", sa.String(64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("video_generation_tasks", "runpod_pod_id")
    op.drop_column("video_generation_tasks", "external_job_id")
