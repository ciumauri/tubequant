"""
Categorias oficiais do YouTube (YouTube Data API v3).
Tabela de referência: ID numérico + nome. Usada para guardar o que a API retorna
(categoryId), sem confundir com Nicho (segmento do sistema para CPM/recomendações).
"""
from sqlalchemy import Column, Integer, String, Boolean
from app.core.database import Base


class YouTubeCategory(Base):
    """
    Categoria oficial do YouTube (videoCategories.list).
    Não confundir com Nicho: categoria = dado da API; nicho = segmento do sistema (CPM, recomendações).
    """
    __tablename__ = "youtube_categories"

    id = Column(Integer, primary_key=True)  # ID oficial da API (ex: 1, 10, 27)
    name = Column(String(128), nullable=False)
    slug = Column(String(128), nullable=True)  # ex: ciencia-e-tecnologia
    is_monetizable = Column(Boolean, nullable=False, default=True)  # Categorias sensíveis (ex: News) podem ter restrições
