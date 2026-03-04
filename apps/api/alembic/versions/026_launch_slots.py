"""Slots de lançamento: is_archived em user_launches.

Revision ID: 026_launch_slots
Revises: 025_magic_score
Create Date: 2026-02-26
"""
from alembic import op
import sqlalchemy as sa

revision = "026_launch_slots"
down_revision = "025_magic_score"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_launches",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("user_launches", "is_archived")
