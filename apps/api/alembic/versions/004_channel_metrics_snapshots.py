"""channel_metrics_snapshots

Revision ID: 004
Revises: 003
Create Date: 2025-02-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "channel_metrics_snapshots",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("channel_id", sa.String(), sa.ForeignKey("channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("view_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("sub_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("video_count", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("channel_id", "snapshot_date", name="uq_channel_snapshot_date"),
    )
    op.create_index("ix_channel_metrics_snapshots_channel_id", "channel_metrics_snapshots", ["channel_id"], unique=False)
    op.create_index("ix_channel_metrics_snapshots_snapshot_date", "channel_metrics_snapshots", ["snapshot_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_channel_metrics_snapshots_snapshot_date", table_name="channel_metrics_snapshots")
    op.drop_index("ix_channel_metrics_snapshots_channel_id", table_name="channel_metrics_snapshots")
    op.drop_table("channel_metrics_snapshots")
