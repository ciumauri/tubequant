"""channels, videos, metrics_history

Revision ID: 002
Revises: 001
Create Date: 2025-02-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "channels",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("thumbnail_url", sa.String(), nullable=True),
        sa.Column("custom_url", sa.String(), nullable=True),
        sa.Column("sub_count", sa.BigInteger(), nullable=True),
        sa.Column("avg_views_baseline", sa.Float(), nullable=True),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_channels_user_id", "channels", ["user_id"], unique=False)

    op.create_table(
        "videos",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("channel_id", sa.String(), sa.ForeignKey("channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("thumbnail_url", sa.String(), nullable=True),
        sa.Column("last_vph", sa.Float(), nullable=True),
        sa.Column("total_views", sa.BigInteger(), nullable=True),
        sa.Column("is_outlier", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_videos_channel_id", "videos", ["channel_id"], unique=False)

    op.create_table(
        "metrics_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, primary_key=True),
        sa.Column("video_id", sa.String(), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("view_count", sa.BigInteger(), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_metrics_history_video_id", "metrics_history", ["video_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_metrics_history_video_id", table_name="metrics_history")
    op.drop_table("metrics_history")
    op.drop_index("ix_videos_channel_id", table_name="videos")
    op.drop_table("videos")
    op.drop_index("ix_channels_user_id", table_name="channels")
    op.drop_table("channels")
