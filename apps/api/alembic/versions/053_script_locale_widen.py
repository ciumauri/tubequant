"""Alarga user_launches.script_locale para tags BCP-47 (fr-FR, zh-CN, …).

Revision ID: 053_script_locale_widen (≤32 chars: alembic_version.version_num em Postgres)
Revises: 052_billing_checkout_channel
Create Date: 2026-05-04

"""

from alembic import op
import sqlalchemy as sa

revision = "053_script_locale_widen"
down_revision = "052_billing_checkout_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "user_launches",
        "script_locale",
        existing_type=sa.String(length=10),
        type_=sa.String(length=24),
        existing_nullable=False,
        server_default="pt-BR",
    )


def downgrade() -> None:
    op.alter_column(
        "user_launches",
        "script_locale",
        existing_type=sa.String(length=24),
        type_=sa.String(length=10),
        existing_nullable=False,
        server_default="pt-BR",
    )
