"""merge 017 and 018

Revision ID: c8a76b5444fe
Revises: 018_add_llm_configs
Create Date: 2026-02-18 11:05:38.115088

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8a76b5444fe'
down_revision: Union[str, None] = '018_add_llm_configs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
