"""Contagem simples das buscas manuais (dashboard «search videos live») para priorizar ingestão Celery."""

from sqlalchemy import BigInteger, Column, DateTime, String
from sqlalchemy.sql import func

from app.core.database import Base


class DiscoveryQueryPopularity(Base):
    __tablename__ = "discovery_query_popularity"

    query_normalized = Column(String(256), primary_key=True)
    use_count = Column(BigInteger(), nullable=False, server_default="0")
    last_seen_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
