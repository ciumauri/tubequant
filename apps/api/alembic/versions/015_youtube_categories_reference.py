"""Add youtube_categories reference table and seed. Optional: channel.youtube_category_id.

Revision ID: 015_youtube_categories
Revises: 014_scraped_thumb_country
Create Date: 2026-02-13

Categorias oficiais do YouTube (API v3). Não confundir com Nicho:
- Categoria = dado da API (esta tabela).
- Nicho = segmento do sistema (UserChannel.category, CPMConfig.niche, tabela niches).
"""
from alembic import op
import sqlalchemy as sa

revision = "015_youtube_categories"
down_revision = "014_scraped_thumb_country"
branch_labels = None
depends_on = None

# IDs e nomes oficiais (YouTube Data API v3 videoCategories)
SEED = [
    (1, "Film & Animation", "film-animation", True),
    (2, "Autos & Vehicles", "autos-vehicles", True),
    (10, "Music", "music", True),
    (15, "Pets & Animals", "pets-animals", True),
    (17, "Sports", "sports", True),
    (19, "Travel & Events", "travel-events", True),
    (20, "Gaming", "gaming", True),
    (22, "People & Blogs", "people-blogs", True),
    (23, "Comedy", "comedy", True),
    (24, "Entertainment", "entertainment", True),
    (25, "News & Politics", "news-politics", False),  # CPM volátil / sensível
    (26, "Howto & Style", "howto-style", True),
    (27, "Education", "education", True),
    (28, "Science & Technology", "science-technology", True),
]


def upgrade():
    op.create_table(
        "youtube_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("slug", sa.String(128), nullable=True),
        sa.Column("is_monetizable", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id"),
    )
    for cat_id, name, slug, monetizable in SEED:
        name_esc = name.replace("'", "''")
        slug_esc = slug.replace("'", "''") if slug else ""
        op.execute(
            f"INSERT INTO youtube_categories (id, name, slug, is_monetizable) "
            f"VALUES ({cat_id}, '{name_esc}', '{slug_esc}', {str(monetizable).upper()})"
        )
    op.add_column(
        "channels",
        sa.Column("youtube_category_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_channels_youtube_category_id",
        "channels",
        "youtube_categories",
        ["youtube_category_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_channels_youtube_category_id",
        "channels",
        ["youtube_category_id"],
        unique=False,
    )


def downgrade():
    op.drop_index("ix_channels_youtube_category_id", table_name="channels")
    op.drop_constraint("fk_channels_youtube_category_id", "channels", type_="foreignkey")
    op.drop_column("channels", "youtube_category_id")
    op.drop_table("youtube_categories")
