"""Média de views do canal (YouTube statistics) no cache global de canais."""

from alembic import op
import sqlalchemy as sa

revision = "066_channel_avg_views_cache"
down_revision = "065_disc_content_lang"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "youtube_channel_subscriber_cache",
        sa.Column("channel_total_views", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "youtube_channel_subscriber_cache",
        sa.Column("channel_video_count", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "youtube_channel_subscriber_cache",
        sa.Column("channel_avg_views", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("youtube_channel_subscriber_cache", "channel_avg_views")
    op.drop_column("youtube_channel_subscriber_cache", "channel_video_count")
    op.drop_column("youtube_channel_subscriber_cache", "channel_total_views")
