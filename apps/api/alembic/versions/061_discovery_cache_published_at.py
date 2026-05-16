"""Coluna published_at no índice discovery (filtro de recência por data de publicação).

Revision ID: 061_disc_pub_at
Revises: 060_job_logs
"""

from alembic import op
import sqlalchemy as sa


revision = "061_disc_pub_at"
down_revision = "060_job_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_youtube_video_discovery_cache_published_at",
        "youtube_video_discovery_cache",
        ["published_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_youtube_video_discovery_cache_published_at",
        table_name="youtube_video_discovery_cache",
    )
    op.drop_column("youtube_video_discovery_cache", "published_at")
