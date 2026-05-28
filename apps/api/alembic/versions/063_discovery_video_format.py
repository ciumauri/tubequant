"""Colunas video_format e duration_seconds no índice discovery."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "063_disc_video_fmt"
down_revision: Union[str, None] = "062_disc_excluded"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("video_format", sa.String(length=8), nullable=True),
    )
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
    )
    op.execute(
        """
        UPDATE youtube_video_discovery_cache
        SET video_format = CASE WHEN is_short THEN 'short' ELSE 'long' END
        WHERE video_format IS NULL
        """
    )
    op.alter_column(
        "youtube_video_discovery_cache",
        "video_format",
        nullable=False,
        server_default="long",
    )
    op.create_index(
        "ix_youtube_video_discovery_cache_video_format",
        "youtube_video_discovery_cache",
        ["video_format"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_youtube_video_discovery_cache_video_format",
        table_name="youtube_video_discovery_cache",
    )
    op.drop_column("youtube_video_discovery_cache", "duration_seconds")
    op.drop_column("youtube_video_discovery_cache", "video_format")
