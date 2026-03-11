"""Rename target_market values to BR and GLOBAL.

Revision ID: 031_br_global
Revises: 030_target_market
Create Date: 2026-03-04

"""
from alembic import op
import sqlalchemy as sa

revision = "031_br_global"
down_revision = "030_target_market"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Migrar dados: national -> BR, global -> GLOBAL
    op.execute("UPDATE user_launches SET target_market = 'BR' WHERE target_market = 'national'")
    op.execute("UPDATE user_launches SET target_market = 'GLOBAL' WHERE target_market = 'global'")
    op.alter_column(
        "user_launches",
        "target_market",
        existing_type=sa.String(20),
        server_default=sa.text("'BR'"),
    )


def downgrade() -> None:
    op.execute("UPDATE user_launches SET target_market = 'national' WHERE target_market = 'BR'")
    op.execute("UPDATE user_launches SET target_market = 'global' WHERE target_market = 'GLOBAL'")
    op.alter_column(
        "user_launches",
        "target_market",
        existing_type=sa.String(20),
        server_default=sa.text("'national'"),
    )
