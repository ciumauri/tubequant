"""user_channels: canais globais + vínculo usuário-canal

Revision ID: 006
Revises: 005
Create Date: 2025-02-06

Canais passam a ser globais (um registro por YouTube channel).
user_channels vincula usuário ao canal (permite vários usuários rastrearem o mesmo canal).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Criar tabela user_channels
    op.create_table(
        "user_channels",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel_id", sa.String(), sa.ForeignKey("channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("user_id", "channel_id"),
    )
    op.create_index("ix_user_channels_channel_id", "user_channels", ["channel_id"], unique=False)

    # 2. Migrar dados: (user_id, id, category) de channels -> user_channels
    op.execute("""
        INSERT INTO user_channels (user_id, channel_id, category)
        SELECT user_id, id, category FROM channels
    """)

    # 3. Remover user_id e category de channels
    op.drop_index("ix_channels_user_id", table_name="channels")
    op.drop_column("channels", "user_id")
    op.drop_column("channels", "category")


def downgrade() -> None:
    # 1. Recolocar colunas em channels
    op.add_column("channels", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("channels", sa.Column("category", sa.String(), nullable=True))

    # 2. Restaurar um user_id por canal (pegar o primeiro user_channel de cada channel_id)
    op.execute("""
        UPDATE channels c
        SET user_id = (
            SELECT uc.user_id FROM user_channels uc WHERE uc.channel_id = c.id LIMIT 1
        ),
        category = (
            SELECT uc.category FROM user_channels uc WHERE uc.channel_id = c.id LIMIT 1
        )
    """)
    op.alter_column("channels", "user_id", nullable=False)
    op.create_index("ix_channels_user_id", "channels", ["user_id"], unique=False)

    # 3. Dropar user_channels
    op.drop_index("ix_user_channels_channel_id", table_name="user_channels")
    op.drop_table("user_channels")
