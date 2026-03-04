"""Magic Score: view_count, channel em scraped_videos; user_launch_outlier_favorites.

Revision ID: 025_magic_score
Revises: 024_user_launches
Create Date: 2026-02-23

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "025_magic_score"
down_revision: Union[str, None] = "024_user_launches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Adicionar colunas em scraped_youtube_videos para Magic Score e Outlier
    op.add_column(
        "scraped_youtube_videos",
        sa.Column("view_count", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "scraped_youtube_videos",
        sa.Column("channel_id", sa.String(64), nullable=True),
    )
    op.add_column(
        "scraped_youtube_videos",
        sa.Column("channel_sub_count", sa.BigInteger(), nullable=True),
    )
    op.create_index(
        "ix_scraped_youtube_videos_channel_id",
        "scraped_youtube_videos",
        ["channel_id"],
        unique=False,
    )

    # 2. Tabela de favoritos de outliers (Dia 1 - Tarefa 1.3)
    op.create_table(
        "user_launch_outlier_favorites",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("launch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("video_id", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["launch_id"], ["user_launches.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_user_launch_outlier_favorites_launch_id",
        "user_launch_outlier_favorites",
        ["launch_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_launch_outlier_favorites_user_launch_video",
        "user_launch_outlier_favorites",
        ["user_id", "launch_id", "video_id"],
        unique=True,
    )

    # 3. Progresso da validação Dia 1 (alert viewed, searches count)
    op.create_table(
        "user_launch_validation_progress",
        sa.Column("launch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("alert_viewed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("searches_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("launch_id"),
        sa.ForeignKeyConstraint(["launch_id"], ["user_launches.id"], ondelete="CASCADE"),
    )


def downgrade() -> None:
    op.drop_table("user_launch_validation_progress")
    op.drop_index(
        "ix_user_launch_outlier_favorites_user_launch_video",
        table_name="user_launch_outlier_favorites",
    )
    op.drop_index(
        "ix_user_launch_outlier_favorites_launch_id",
        table_name="user_launch_outlier_favorites",
    )
    op.drop_table("user_launch_outlier_favorites")

    op.drop_index("ix_scraped_youtube_videos_channel_id", table_name="scraped_youtube_videos")
    op.drop_column("scraped_youtube_videos", "channel_sub_count")
    op.drop_column("scraped_youtube_videos", "channel_id")
    op.drop_column("scraped_youtube_videos", "view_count")
