"""platform_settings: chave/valor para flags administráveis (ex.: estratégia de render de vídeo).

Revision ID: 048_platform_settings
Revises: 047_vidgen_runpod_cols
Create Date: 2026-04-07

"""
from alembic import op
import sqlalchemy as sa

revision = "048_platform_settings"
down_revision = "047_vidgen_runpod_cols"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("platform_settings")
