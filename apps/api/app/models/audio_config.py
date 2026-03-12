"""Modelos para configuração de áudio TTS (BYOK) — múltiplas chaves por provedor."""

import uuid

from sqlalchemy import Column, String, Text, Boolean, DateTime, JSON
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class UserAudioConfig(Base):
    """
    Configuração de áudio TTS do usuário (BYOK).
    Permite múltiplas configs por provedor (ex.: várias contas ElevenLabs free).
    """

    __tablename__ = "user_audio_configs"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    provider_id = Column(String(50), nullable=False)  # elevenlabs, aws_polly, noiz_ai, melo_tts
    display_name = Column(String(100))  # ex.: "Conta Free 1", "ElevenLabs Pro"
    credentials_encrypted = Column(Text, nullable=False)  # JSON criptografado
    voice_id = Column(String(100))  # ID da voz (específico por provedor)
    voice_settings = Column(JSON)  # stability, speed, etc.
    is_active = Column(Boolean, default=True)
    custom_settings = Column(JSON)  # _enabled, _primary
    last_used_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
