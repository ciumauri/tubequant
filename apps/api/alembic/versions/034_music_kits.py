"""Add music_kits table for Suno Master Studio (kits por usuário).

Revision ID: 034_music_kits
Revises: 033_real_model_used
Create Date: 2026-03-05

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "034_music_kits"
down_revision = "033_real_model_used"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "music_kits",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("album_title", sa.String(length=256), nullable=False),
        sa.Column("task_ids", sa.Text(), nullable=True),
        sa.Column("tracks", sa.Text(), nullable=False),
        sa.Column("youtube_ready_txt", sa.Text(), nullable=False),
        sa.Column("seo_txt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_music_kits_user_id"), "music_kits", ["user_id"], unique=False)
    op.create_index(
        "ix_music_kits_user_created",
        "music_kits",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_music_kits_user_created", table_name="music_kits")
    op.drop_index(op.f("ix_music_kits_user_id"), table_name="music_kits")
    op.drop_table("music_kits")
