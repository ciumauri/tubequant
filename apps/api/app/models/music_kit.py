"""Kits de música gerados via Suno (Suno Master Studio) por usuário."""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class MusicKit(Base):
    """
    Kit de produção gerado pelo Suno: álbum (tracks + YOUTUBE_READY + SEO).
    Persistido por usuário para listar "minhas músicas" na conta.
    """

    __tablename__ = "music_kits"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    album_title = Column(String(256), nullable=False)
    task_ids = Column(Text, nullable=True)  # JSON array de task_id da Suno
    tracks = Column(Text, nullable=False)   # JSON array de { title, audio_url, image_url, duration }
    youtube_ready_txt = Column(Text, nullable=False)
    seo_txt = Column(Text, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
