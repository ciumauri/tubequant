"""Coluna is_faceless no índice discovery (classificação na ingestão).

Revision ID: 068_disc_is_faceless
Revises: 067_channel_default_language
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "068_disc_is_faceless"
down_revision: Union[str, None] = "067_channel_default_language"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("is_faceless", sa.Boolean(), nullable=True),
    )
    op.create_index(
        "idx_discovery_cache_faceless",
        "youtube_video_discovery_cache",
        ["is_faceless"],
    )


def downgrade() -> None:
    op.drop_index("idx_discovery_cache_faceless", table_name="youtube_video_discovery_cache")
    op.drop_column("youtube_video_discovery_cache", "is_faceless")
