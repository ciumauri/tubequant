"""Idioma padrão do canal (channels.list snippet.defaultLanguage)."""

from alembic import op
import sqlalchemy as sa

revision = "067_channel_default_language"
down_revision = "066_channel_avg_views_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "youtube_channel_subscriber_cache",
        sa.Column("channel_default_language", sa.String(length=8), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("youtube_channel_subscriber_cache", "channel_default_language")
