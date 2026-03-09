"""Add sidebar_module_visibility table for admin module visibility.

Revision ID: 035_sidebar_module_visibility
Revises: 034_music_kits
Create Date: 2026-03-05

"""
from alembic import op
import sqlalchemy as sa

revision = "035_sidebar_module_visibility"
down_revision = "034_music_kits"
branch_labels = None
depends_on = None

# Page IDs do sidebar (creator + ferramentas + config + support). Admin pages não listados (sempre visíveis para admin).
DEFAULT_PAGE_IDS = [
    "dashboard", "my-launches", "keyword-analyzer", "niches", "explorar-nichos",
    "channel-stats", "insights", "ranking",
    "banco-titulos", "channel-discovery", "rastreador-canais", "gerador-conteudo",
    "music-studio", "earnings-estimator",
    "billing", "configuracoes", "ajuda",
]


def upgrade() -> None:
    op.create_table(
        "sidebar_module_visibility",
        sa.Column("page_id", sa.String(64), primary_key=True),
        sa.Column("visibility", sa.String(16), nullable=False, server_default="active"),
    )
    conn = op.get_bind()
    for page_id in DEFAULT_PAGE_IDS:
        conn.execute(sa.text("INSERT INTO sidebar_module_visibility (page_id, visibility) VALUES (:pid, 'active')"), {"pid": page_id})


def downgrade() -> None:
    op.drop_table("sidebar_module_visibility")
