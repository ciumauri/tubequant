"""Tabela discovery_job_logs — auditoria/stream dos jobs Celery discovery.

Revision ID: 060_job_logs (≤32 chars)
Revises: 059_discovery_pop
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "060_job_logs"
down_revision = "059_discovery_pop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discovery_job_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("job_name", sa.String(length=64), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_discovery_job_logs_created_at",
        "discovery_job_logs",
        ["created_at"],
    )
    op.create_index(
        "ix_discovery_job_logs_job_name",
        "discovery_job_logs",
        ["job_name"],
    )


def downgrade() -> None:
    op.drop_index("ix_discovery_job_logs_job_name", table_name="discovery_job_logs")
    op.drop_index("ix_discovery_job_logs_created_at", table_name="discovery_job_logs")
    op.drop_table("discovery_job_logs")
