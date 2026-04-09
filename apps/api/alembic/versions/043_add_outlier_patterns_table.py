"""Add outlier_patterns table (encadeada após 042; corrige ref. quebrada a 031).

Revision ID: 043_outlier_patterns
Revises: 042_add_cfg_name
Create Date: 2026-03-24

Upgrade idempotente: se a tabela já existir (deploy anterior / SQL manual), só
garante índices e avança a revisão sem erro.

"""
from alembic import op
import sqlalchemy as sa

revision = "043_outlier_patterns"
down_revision = "042_add_cfg_name"
branch_labels = None
depends_on = None

_INDEXES = (
    ("ix_outlier_patterns_niche_original", ["niche_original"]),
    ("ix_outlier_patterns_performance_score", ["performance_score"]),
    ("ix_outlier_patterns_word_count", ["word_count"]),
    ("ix_outlier_patterns_created_at", ["created_at"]),
)


def upgrade():
    conn = op.get_bind()
    insp = sa.inspect(conn)

    if "outlier_patterns" not in insp.get_table_names():
        op.create_table(
            "outlier_patterns",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("video_id", sa.String(length=255), nullable=False),
            sa.Column("niche_original", sa.String(length=100), nullable=False),
            sa.Column("structure_neutral", sa.Text(), nullable=False),
            sa.Column("logical_flow", sa.String(length=1000), nullable=True),
            sa.Column("word_count", sa.Integer(), nullable=False),
            sa.Column("performance_score", sa.Float(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("video_id"),
        )

    insp = sa.inspect(conn)
    existing = {ix["name"] for ix in insp.get_indexes("outlier_patterns")}
    for name, cols in _INDEXES:
        if name not in existing:
            op.create_index(name, "outlier_patterns", cols)


def downgrade():
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if "outlier_patterns" not in insp.get_table_names():
        return

    existing = {ix["name"] for ix in insp.get_indexes("outlier_patterns")}
    for name, _ in reversed(_INDEXES):
        if name in existing:
            op.drop_index(name, table_name="outlier_patterns")

    op.drop_table("outlier_patterns")
