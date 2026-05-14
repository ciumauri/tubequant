"""Colunas de refresco métrico + tabela baseline por canal (discovery).

Revision ID: 058_discovery_cache_refresh_and_baseline
Revises: 057_youtube_video_discovery_cache
"""

from alembic import op
import sqlalchemy as sa


revision = "058_discovery_cache_refresh_and_baseline"
down_revision = "057_youtube_video_discovery_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("last_metrics_refresh_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("outlier_z_score", sa.Double(), nullable=True),
    )
    op.create_index(
        "ix_youtube_video_discovery_cache_last_metrics_refresh",
        "youtube_video_discovery_cache",
        ["last_metrics_refresh_at"],
    )

    op.create_table(
        "youtube_channel_discovery_baseline",
        sa.Column("channel_id", sa.String(length=64), nullable=False),
        sa.Column("mean_view_count", sa.Double(), nullable=False),
        sa.Column("std_view_count", sa.Double(), nullable=True),
        sa.Column("sample_n", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("channel_id"),
    )
    op.create_index(
        "ix_youtube_channel_discovery_baseline_updated_at",
        "youtube_channel_discovery_baseline",
        ["updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_youtube_channel_discovery_baseline_updated_at",
        table_name="youtube_channel_discovery_baseline",
    )
    op.drop_table("youtube_channel_discovery_baseline")
    op.drop_index(
        "ix_youtube_video_discovery_cache_last_metrics_refresh",
        table_name="youtube_video_discovery_cache",
    )
    op.drop_column("youtube_video_discovery_cache", "outlier_z_score")
    op.drop_column("youtube_video_discovery_cache", "last_metrics_refresh_at")
