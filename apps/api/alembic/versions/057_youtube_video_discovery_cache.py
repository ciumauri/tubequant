"""Tabela youtube_video_discovery_cache — índice de vídeos vistos na busca live.

Revision ID: 057_video_discovery_cache (≤32 chars: alembic_version.version_num em Postgres)
Revises: 056_subscriber_cache
"""

from alembic import op
import sqlalchemy as sa


revision = "057_video_discovery_cache"
down_revision = "056_subscriber_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "youtube_video_discovery_cache",
        sa.Column("video_id", sa.String(length=32), nullable=False),
        sa.Column("channel_id", sa.String(length=64), nullable=True),
        sa.Column("channel_title", sa.String(length=256), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("thumbnail_url", sa.String(length=512), nullable=True),
        sa.Column("view_count", sa.BigInteger(), nullable=True),
        sa.Column("subscriber_count", sa.BigInteger(), nullable=True),
        sa.Column("outlier_score", sa.Double(), nullable=True),
        sa.Column("is_short", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("category_id", sa.String(length=16), nullable=True),
        sa.Column("country", sa.String(length=8), nullable=True),
        sa.Column("last_query_label", sa.String(length=128), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("video_id"),
    )
    op.create_index(
        "ix_youtube_video_discovery_cache_updated_at",
        "youtube_video_discovery_cache",
        ["updated_at"],
    )
    op.create_index(
        "ix_youtube_video_discovery_cache_channel_id",
        "youtube_video_discovery_cache",
        ["channel_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_youtube_video_discovery_cache_channel_id",
        table_name="youtube_video_discovery_cache",
    )
    op.drop_index(
        "ix_youtube_video_discovery_cache_updated_at",
        table_name="youtube_video_discovery_cache",
    )
    op.drop_table("youtube_video_discovery_cache")
