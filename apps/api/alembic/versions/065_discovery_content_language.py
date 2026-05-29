"""Coluna content_language no índice discovery (filtro por idioma).

Revision ID: 065_disc_content_lang
Revises: 064_disc_loo_perf
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "065_disc_content_lang"
down_revision: Union[str, None] = "064_disc_loo_perf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "youtube_video_discovery_cache",
        sa.Column("content_language", sa.String(length=8), nullable=True),
    )
    op.create_index(
        "ix_yvdc_content_language",
        "youtube_video_discovery_cache",
        ["content_language"],
    )


def downgrade() -> None:
    op.drop_index("ix_yvdc_content_language", table_name="youtube_video_discovery_cache")
    op.drop_column("youtube_video_discovery_cache", "content_language")
