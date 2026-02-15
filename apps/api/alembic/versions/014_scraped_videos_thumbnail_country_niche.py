"""Add thumbnail_url, country, niche_id, subniche_id to scraped_youtube_videos

Revision ID: 014_scraped_thumb_country
Revises: 013_scraped_youtube
Create Date: 2026-02-13

"""
from alembic import op
import sqlalchemy as sa

revision = "014_scraped_thumb_country"
down_revision = "013_scraped_youtube"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("scraped_youtube_videos", sa.Column("thumbnail_url", sa.String(512), nullable=True))
    op.add_column("scraped_youtube_videos", sa.Column("country", sa.String(8), nullable=True))
    op.add_column("scraped_youtube_videos", sa.Column("niche_id", sa.BigInteger(), nullable=True))
    op.add_column("scraped_youtube_videos", sa.Column("subniche_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_scraped_youtube_videos_niche_id",
        "scraped_youtube_videos",
        "niches",
        ["niche_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_scraped_youtube_videos_subniche_id",
        "scraped_youtube_videos",
        "subniches",
        ["subniche_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_scraped_youtube_videos_country", "scraped_youtube_videos", ["country"], unique=False)
    op.create_index("ix_scraped_youtube_videos_niche_id", "scraped_youtube_videos", ["niche_id"], unique=False)


def downgrade():
    op.drop_index("ix_scraped_youtube_videos_niche_id", table_name="scraped_youtube_videos")
    op.drop_index("ix_scraped_youtube_videos_country", table_name="scraped_youtube_videos")
    op.drop_constraint("fk_scraped_youtube_videos_subniche_id", "scraped_youtube_videos", type_="foreignkey")
    op.drop_constraint("fk_scraped_youtube_videos_niche_id", "scraped_youtube_videos", type_="foreignkey")
    op.drop_column("scraped_youtube_videos", "subniche_id")
    op.drop_column("scraped_youtube_videos", "niche_id")
    op.drop_column("scraped_youtube_videos", "country")
    op.drop_column("scraped_youtube_videos", "thumbnail_url")
