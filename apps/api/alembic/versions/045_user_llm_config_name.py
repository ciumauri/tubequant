"""Add config_name to user_llm_configs for multiple keys per provider.

Revision ID: 045_user_llm_config_name
Revises: 044_add_seo_results_table
Create Date: 2026-04-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "045_user_llm_config_name"
down_revision: Union[str, None] = "044_add_seo_results_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in inspect(bind).get_columns("user_llm_configs")}
    if "config_name" in cols:
        return
    op.add_column(
        "user_llm_configs",
        sa.Column("config_name", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in inspect(bind).get_columns("user_llm_configs")}
    if "config_name" in cols:
        op.drop_column("user_llm_configs", "config_name")
