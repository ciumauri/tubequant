"""Colunas LOO para filtrar outliers no SQL (views vs média do canal).

Revision ID: 064_disc_loo_perf
Revises: 063_disc_video_fmt
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "064_disc_loo_perf"
down_revision: Union[str, None] = "063_disc_video_fmt"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("loo_mean_views", sa.Float(), nullable=True),
    )
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("performance_vs_channel", sa.Float(), nullable=True),
    )
    op.create_index(
        "ix_yvdc_performance_vs_channel",
        "youtube_video_discovery_cache",
        ["performance_vs_channel"],
    )
    op.create_index(
        "ix_yvdc_outlier_z_score",
        "youtube_video_discovery_cache",
        ["outlier_z_score"],
    )


def downgrade() -> None:
    op.drop_index("ix_yvdc_outlier_z_score", table_name="youtube_video_discovery_cache")
    op.drop_index("ix_yvdc_performance_vs_channel", table_name="youtube_video_discovery_cache")
    op.drop_column("youtube_video_discovery_cache", "performance_vs_channel")
    op.drop_column("youtube_video_discovery_cache", "loo_mean_views")
