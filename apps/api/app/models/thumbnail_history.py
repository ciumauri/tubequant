"""Histórico de gerações de thumbnail (Motor E híbrido: Nano Banana 2 / Pro)."""

import uuid

from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class ThumbnailHistory(Base):
    """
    Variações de thumbnail por projeto/sessão.
    project_id: opcional, ex. content_plan_id ou kit session.
    tier_at_generation: 'free' (quota 20/dia) ou 'pro' (API key do usuário).
    """

    __tablename__ = "thumbnail_history"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(128), nullable=True, index=True)  # content_plan_id ou kit_viral_<id>

    image_url = Column(Text, nullable=False)
    model_used = Column(String(64), nullable=False)  # 'Nano Banana 2' | 'Nano Banana Pro' | 'Nano Banana 2 (Fallback)'
    real_model_used = Column(String(64), nullable=True)  # quando fallback: modelo efetivo (ex. 'Nano Banana 2') para monitorar falhas do Imagen 4
    prompt_text = Column(Text, nullable=False)
    ctr_score = Column(Integer, nullable=True)  # nota do Simulador de CTR
    tier_at_generation = Column(String(32), nullable=False)  # 'free' | 'pro'

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
