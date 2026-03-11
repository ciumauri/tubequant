"""Rename sidebar_module_visibility page_id from Portuguese to English.

Revision ID: 036_sidebar_english_ids
Revises: 035_sidebar_module_visibility
Create Date: 2026-03-05

"""
from alembic import op
import sqlalchemy as sa

revision = "036_sidebar_english_ids"
down_revision = "035_sidebar_module_visibility"
branch_labels = None
depends_on = None

# page_id antigo (PT) -> novo (EN)
PAGE_ID_RENAME = [
    ("explorar-nichos", "explore-niches"),
    ("banco-titulos", "title-bank"),
    ("rastreador-canais", "channel-tracker"),
    ("gerador-conteudo", "content-generator"),
    ("configuracoes", "settings"),
    ("ajuda", "help"),
]


def upgrade() -> None:
    conn = op.get_bind()
    for old_id, new_id in PAGE_ID_RENAME:
        r = conn.execute(
            sa.text("SELECT visibility FROM sidebar_module_visibility WHERE page_id = :oid"),
            {"oid": old_id},
        )
        row = r.fetchone()
        if row:
            vis = row[0]
            conn.execute(
                sa.text("INSERT INTO sidebar_module_visibility (page_id, visibility) VALUES (:nid, :vis)"),
                {"nid": new_id, "vis": vis},
            )
            conn.execute(
                sa.text("DELETE FROM sidebar_module_visibility WHERE page_id = :oid"),
                {"oid": old_id},
            )


def downgrade() -> None:
    conn = op.get_bind()
    for old_id, new_id in PAGE_ID_RENAME:
        r = conn.execute(
            sa.text("SELECT visibility FROM sidebar_module_visibility WHERE page_id = :nid"),
            {"nid": new_id},
        )
        row = r.fetchone()
        if row:
            vis = row[0]
            conn.execute(
                sa.text("INSERT INTO sidebar_module_visibility (page_id, visibility) VALUES (:oid, :vis)"),
                {"oid": old_id, "vis": vis},
            )
            conn.execute(
                sa.text("DELETE FROM sidebar_module_visibility WHERE page_id = :nid"),
                {"nid": new_id},
            )
