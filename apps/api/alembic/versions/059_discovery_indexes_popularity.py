"""Índices para feed discovery + popularidade de buscas (seed Celery).

Revision ID: 059_discovery_pop (≤32 chars; alembic_version VARCHAR(32))
Revises: 058_discovery_refresh
"""

from alembic import op
import sqlalchemy as sa


revision = "059_discovery_pop"
down_revision = "058_discovery_refresh"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS ix_youtube_video_discovery_cache_z_score_nl
            ON youtube_video_discovery_cache (outlier_z_score DESC NULLS LAST)
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS ix_youtube_video_discovery_cache_country_seen
            ON youtube_video_discovery_cache (country, first_seen_at DESC)
            """
        )
    )

    op.create_table(
        "discovery_query_popularity",
        sa.Column(
            "query_normalized",
            sa.String(length=256),
            nullable=False,
        ),
        sa.Column(
            "use_count",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("query_normalized"),
    )
    op.create_index(
        "ix_discovery_query_popularity_use_count",
        "discovery_query_popularity",
        ["use_count"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_discovery_query_popularity_use_count",
        table_name="discovery_query_popularity",
    )
    op.drop_table("discovery_query_popularity")

    op.execute(
        sa.text(
            'DROP INDEX IF EXISTS ix_youtube_video_discovery_cache_country_seen'
        )
    )
    op.execute(
        sa.text(
            'DROP INDEX IF EXISTS ix_youtube_video_discovery_cache_z_score_nl'
        )
    )
