"""Add scraped_youtube_videos table (dados raspados do YouTube, sem API)

Revision ID: 013_scraped_youtube
Revises: 012_add_scraper_scheduler
Create Date: 2026-02-13

"""
from alembic import op
import sqlalchemy as sa

revision = "013_scraped_youtube"
down_revision = "012_add_scraper_scheduler"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scraped_youtube_videos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("scraped_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("video_id", sa.String(16), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("view_count_text", sa.String(64), nullable=True),
        sa.Column("channel_title", sa.String(256), nullable=True),
        sa.Column("source", sa.String(64), nullable=False, server_default="search"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scraped_youtube_videos_video_id", "scraped_youtube_videos", ["video_id"], unique=False)
    op.create_index("ix_scraped_youtube_videos_scraped_at", "scraped_youtube_videos", ["scraped_at"], unique=False)


def downgrade():
    op.drop_index("ix_scraped_youtube_videos_scraped_at", table_name="scraped_youtube_videos")
    op.drop_index("ix_scraped_youtube_videos_video_id", table_name="scraped_youtube_videos")
    op.drop_table("scraped_youtube_videos")
