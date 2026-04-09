"""Add sort_order to user_llm_configs for BYOK fallback priority.

Revision ID: 046_user_llm_config_sort_order
Revises: 045_user_llm_config_name
Create Date: 2026-04-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision: str = "046_user_llm_config_sort_order"
down_revision: Union[str, None] = "045_user_llm_config_name"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in inspect(bind).get_columns("user_llm_configs")}
    if "sort_order" not in cols:
        op.add_column(
            "user_llm_configs",
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        )
    conn = op.get_bind()
    rows = conn.execute(
        text(
            "SELECT id, user_id, created_at FROM user_llm_configs "
            "ORDER BY user_id, created_at, id"
        )
    ).fetchall()
    by_user: dict = {}
    for row in rows:
        rid, uid, _ca = row[0], row[1], row[2]
        by_user.setdefault(str(uid), []).append(rid)
    for _uid, ids in by_user.items():
        for order, rid in enumerate(ids):
            conn.execute(
                text("UPDATE user_llm_configs SET sort_order = :so WHERE id = :id"),
                {"so": order, "id": rid},
            )
    op.alter_column("user_llm_configs", "sort_order", server_default=None)


def downgrade() -> None:
    op.drop_column("user_llm_configs", "sort_order")
