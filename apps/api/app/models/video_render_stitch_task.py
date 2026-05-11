"""Tarefas assíncronas de render stitch (colagem áudio + visual por beat / FFmpeg)."""

import uuid

from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class VideoRenderStitchTask(Base):
    """
    Job de colagem final (stitch): um MP4 alinhado às duration_sec reais da narração segmentada.
    Estados expostos ao Kit via polling (como NarrationTask / VideoGenerationTask).
    """

    __tablename__ = "video_render_stitch_tasks"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    project_id = Column(String(100), nullable=True)

    # pending | processing | completed | failed
    status = Column(String(20), nullable=False, default="pending", index=True)
    progress = Column(Integer, nullable=False, default=0)
    current_step = Column(String(200), nullable=True)

    request_payload_json = Column(Text, nullable=True)
    result_video_path = Column(String(500), nullable=True)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
