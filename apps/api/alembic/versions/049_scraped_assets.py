"""scraped_assets: cache de URLs públicas de B-roll obtidas por scraper (ex.: Mixkit).

Revision ID: 049_scraped_assets
Revises: 048_platform_settings
Create Date: 2026-04-21

"""
from alembic import op
import sqlalchemy as sa

revision = "049_scraped_assets"
down_revision = "048_platform_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scraped_assets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_id", sa.String(32), nullable=False),
        sa.Column("query_normalized", sa.String(512), nullable=False),
        sa.Column("source_page_url", sa.Text(), nullable=True),
        sa.Column("public_url", sa.Text(), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=True),
        sa.Column("duration_sec", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id", "query_normalized", name="uq_scraped_assets_source_query"),
    )


def downgrade() -> None:
    op.drop_table("scraped_assets")
