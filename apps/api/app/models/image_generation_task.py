"""Modelo para tarefas assíncronas de geração de imagem (thumbnail, cena)."""

import uuid

from sqlalchemy import Column, Integer, String, Text, DateTime, JSON
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class ImageGenerationTask(Base):
    """
    Tarefa de geração de imagem em background (thumbnail ou cena).
    Permite polling de status e retorno de image_url / download_url ao concluir.
    """

    __tablename__ = "image_generation_tasks"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    task_type = Column(String(20), nullable=False, index=True)  # 'thumbnail' | 'image'

    status = Column(String(20), nullable=False, default="pending", index=True)  # pending | processing | completed | failed
    progress = Column(Integer, nullable=False, default=0)  # 0–100
    current_step = Column(String(200), nullable=True)

    result_image_url = Column(Text, nullable=True)
    result_download_url = Column(String(500), nullable=True)
    result_metadata = Column(JSON, nullable=True)  # prompt_used, thumbnail_text, model_used, etc.
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
