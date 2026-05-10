"""Coluna JSON/Text para resultado segmentado da narração assíncrona.

Revision ID: 054_narration_task_result_payload
Revises: 053_script_locale_widen
"""

from alembic import op
import sqlalchemy as sa

revision = "054_narration_task_result_payload"
down_revision = "053_script_locale_widen"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "narration_tasks",
        sa.Column("result_payload_json", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("narration_tasks", "result_payload_json")
