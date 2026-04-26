"""Modelo para tarefas assíncronas de geração de vídeo a partir de JSON."""

import uuid

from sqlalchemy import Column, Integer, String, Text, DateTime, JSON
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class VideoGenerationTask(Base):
    """
    Tarefa de geração de vídeo em background (slides de imagens com zoom).
    Permite polling de status e retorno de output_files (URLs no R2) ao concluir.
    """

    __tablename__ = "video_generation_tasks"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)

    status = Column(String(20), nullable=False, default="pending", index=True)  # pending | processing | completed | failed
    progress = Column(Integer, nullable=False, default=0)  # 0–100
    current_step = Column(String(200), nullable=True)  # Enfileirado | Baixando Assets | Renderizando | Finalizado

    output_files = Column(JSON, nullable=True)  # lista de URLs (R2/S3) dos MP4 gerados
    error_message = Column(Text, nullable=True)

    # RunPod: id do job serverless (GET /status) ou correlacionar webhook; pod sob demanda (terminar após render)
    external_job_id = Column(String(128), nullable=True)
    runpod_pod_id = Column(String(64), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
