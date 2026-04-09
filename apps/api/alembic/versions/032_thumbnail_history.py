"""Add thumbnail_history table for Motor E hybrid (Nano Banana 2 / Pro).

Revision ID: 032_thumbnail_history
Revises: 031_br_global

Nota: antes dependia de 032_add_outlier_patterns_table (removida; outlier_patterns
passa a ser criada em 043_outlier_patterns após 042).

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "032_thumbnail_history"
down_revision = "031_br_global"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "thumbnail_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.String(length=128), nullable=True),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("model_used", sa.String(length=64), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("ctr_score", sa.Integer(), nullable=True),
        sa.Column("tier_at_generation", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_thumbnail_history_user_id"), "thumbnail_history", ["user_id"], unique=False)
    op.create_index(op.f("ix_thumbnail_history_project_id"), "thumbnail_history", ["project_id"], unique=False)
    op.create_index(
        "ix_thumbnail_history_user_created",
        "thumbnail_history",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_thumbnail_history_user_created", table_name="thumbnail_history")
    op.drop_index(op.f("ix_thumbnail_history_project_id"), table_name="thumbnail_history")
    op.drop_index(op.f("ix_thumbnail_history_user_id"), table_name="thumbnail_history")
    op.drop_table("thumbnail_history")
