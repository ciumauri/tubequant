"""Add sort_order to user_llm_configs for drag order in UI.

Revision ID: 043_user_llm_config_sort_order
Revises: 043_outlier_patterns
Create Date: 2026-04-08

Encadeada após criação de outlier_patterns para evitar dois heads no Alembic.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "043_user_llm_config_sort_order"
down_revision = "043_outlier_patterns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in inspect(bind).get_columns("user_llm_configs")}
    if "sort_order" in cols:
        return
    op.add_column(
        "user_llm_configs",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in inspect(bind).get_columns("user_llm_configs")}
    if "sort_order" in cols:
        op.drop_column("user_llm_configs", "sort_order")
