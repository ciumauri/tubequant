"""Tabela youtube_channel_subscriber_cache — inscritos por canal (TTL) para busca live.

Revision ID: 056_subscriber_cache (≤32 chars: alembic_version.version_num em Postgres)
Revises: 055_video_render_stitch_tasks
"""

from alembic import op
import sqlalchemy as sa


revision = "056_subscriber_cache"
down_revision = "055_video_render_stitch_tasks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "youtube_channel_subscriber_cache",
        sa.Column("channel_id", sa.String(length=64), nullable=False),
        sa.Column("subscriber_count", sa.BigInteger(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("channel_id"),
    )
    op.create_index(
        "ix_youtube_channel_subscriber_cache_updated_at",
        "youtube_channel_subscriber_cache",
        ["updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_youtube_channel_subscriber_cache_updated_at",
        table_name="youtube_channel_subscriber_cache",
    )
    op.drop_table("youtube_channel_subscriber_cache")
