"""channel view_count, video_count

Revision ID: 003
Revises: 002
Create Date: 2025-02-05

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("channels", sa.Column("view_count", sa.BigInteger(), nullable=True))
    op.add_column("channels", sa.Column("video_count", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("channels", "video_count")
    op.drop_column("channels", "view_count")
