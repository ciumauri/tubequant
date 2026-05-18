"""Blocklist de vídeos removidos do índice discovery.

Revision ID: 062_disc_excluded
Revises: 061_disc_pub_at
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "062_disc_excluded"
down_revision = "061_disc_pub_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "youtube_video_discovery_excluded",
        sa.Column("video_id", sa.String(length=32), nullable=False),
        sa.Column("excluded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "excluded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["excluded_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("video_id"),
    )


def downgrade() -> None:
    op.drop_table("youtube_video_discovery_excluded")
