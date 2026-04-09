"""044_add_seo_results_table

Revision ID: 044_add_seo_results_table
Revises: 043_user_llm_config_sort_order
Create Date: 2026-03-25 10:58:00.000000

Upgrade idempotente: bases que já aplicaram esta revisão com a cadeia antiga
(044 após 043_outlier) já têm seo_results; ao reencadear 044 após 043_user,
evita DuplicateTable.

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "044_add_seo_results_table"
down_revision: Union[str, None] = "043_user_llm_config_sort_order"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = insp.get_table_names()

    if "seo_results" not in tables:
        op.create_table(
            "seo_results",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("user_id", sa.UUID(), nullable=False),
            sa.Column("video_text", sa.Text(), nullable=False),
            sa.Column("primary_keyword", sa.String(length=200), nullable=False),
            sa.Column("viral_titles", sa.JSON(), nullable=False),
            sa.Column("youtube_description", sa.Text(), nullable=False),
            sa.Column("tags", sa.Text(), nullable=False),
            sa.Column("chapters", sa.Text(), nullable=False),
            sa.Column("hashtags", sa.JSON(), nullable=False),
            sa.Column("generation_method", sa.String(length=50), nullable=False),
            sa.Column("success", sa.Boolean(), nullable=False),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=True,
            ),
            sa.PrimaryKeyConstraint("id"),
        )

    insp = sa.inspect(conn)
    if "seo_results" in insp.get_table_names():
        idx_names = {ix["name"] for ix in insp.get_indexes("seo_results")}
        if "ix_seo_results_user_id" not in idx_names:
            op.create_index(
                op.f("ix_seo_results_user_id"),
                "seo_results",
                ["user_id"],
                unique=False,
            )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if "seo_results" not in insp.get_table_names():
        return
    idx_names = {ix["name"] for ix in insp.get_indexes("seo_results")}
    if "ix_seo_results_user_id" in idx_names:
        op.drop_index(op.f("ix_seo_results_user_id"), table_name="seo_results")
    op.drop_table("seo_results")
