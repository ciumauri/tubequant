"""Add scraper scheduler tables: scraper_settings and scraper_runs

Revision ID: 012_add_scraper_scheduler
Revises: 011_add_starter_ai_tables
Create Date: 2026-02-12 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "012_add_scraper_scheduler"
down_revision = "011_add_starter_ai_tables"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scraper_settings",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
        sa.Column("scraper_name", sa.String(length=128), nullable=False),
        sa.Column("run_interval_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scraper_name", name="uq_scraper_settings_name"),
    )
    op.create_index("ix_scraper_settings_scraper_name", "scraper_settings", ["scraper_name"], unique=True)

    op.create_table(
        "scraper_runs",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
        sa.Column("scraper_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_sec", sa.Integer(), nullable=True),
        sa.Column("items_collected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scraper_runs_scraper_name", "scraper_runs", ["scraper_name"], unique=False)
    op.create_index("ix_scraper_runs_started_at", "scraper_runs", ["started_at"], unique=False)


def downgrade():
    op.drop_index("ix_scraper_runs_started_at", table_name="scraper_runs")
    op.drop_index("ix_scraper_runs_scraper_name", table_name="scraper_runs")
    op.drop_table("scraper_runs")
    op.drop_index("ix_scraper_settings_scraper_name", table_name="scraper_settings")
    op.drop_table("scraper_settings")
