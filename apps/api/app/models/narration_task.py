"""Modelo para tarefas assíncronas de geração de narração (TTS)."""

import uuid

from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class NarrationTask(Base):
    """
    Tarefa de geração de narração em background.
    Permite polling de status e progresso (ex.: "Processando parte 2 de 5...").
    """

    __tablename__ = "narration_tasks"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    config_id = Column(CompatUUID(), nullable=True)  # user_audio_configs.id
    project_id = Column(String(100), nullable=True)

    # Status: pending | processing | completed | failed
    status = Column(String(20), nullable=False, default="pending", index=True)
    progress = Column(Integer, nullable=False, default=0)  # 0–100
    total_chunks = Column(Integer, nullable=True)
    current_step = Column(String(200), nullable=True)  # ex: "Gerando parte 2 de 5..."

    result_path = Column(String(500), nullable=True)  # path relativo em storage/audio
    error_message = Column(Text, nullable=True)
    # JSON: modo segmentado — lista de segmentos, erros parciais, flags (ver GenerateNarrationUseCase)
    result_payload_json = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
