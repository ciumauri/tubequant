"""Modelos para configuração de LLMs com BYOK (Bring Your Own Key)."""

from sqlalchemy import Column, String, Text, Boolean, DateTime, Integer, JSON
from sqlalchemy.sql import func
from app.core.database import Base
from app.core.db_compat import CompatUUID
import uuid


class LLMProvider(Base):
    """Configuração de provedor LLM."""

    __tablename__ = "llm_providers"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), unique=True, nullable=False)  # openai, gemini, groq, anthropic
    display_name = Column(String(100), nullable=False)
    description = Column(Text)
    base_url = Column(String(500))
    is_active = Column(Boolean, default=True)
    requires_api_key = Column(Boolean, default=True)
    supported_models = Column(JSON)  # Lista de modelos suportados
    pricing_info = Column(JSON)  # Informações de preços
    rate_limits = Column(JSON)  # Limites de taxa
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class UserLLMConfig(Base):
    """Configuração de LLM do usuário (BYOK)."""

    __tablename__ = "user_llm_configs"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    provider_id = Column(String(50), nullable=False)  # openai, gemini, groq, anthropic
    # Nome amigável (ex.: "Gemini trabalho", "OpenAI backup") — várias chaves do mesmo provedor.
    config_name = Column(String(100), nullable=True)
    # Ordem de tentativa nas chamadas BYOK (0 = primeiro). Igual conceito à prioridade em dados híbridos.
    sort_order = Column(Integer, nullable=False, default=0)
    api_key = Column(Text, nullable=False)  # Criptografado
    model_name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, nullable=False, server_default="0")
    custom_settings = Column(JSON)  # Configurações customizadas
    usage_stats = Column(JSON)  # Estatísticas de uso
    last_used_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class LLMUsageLog(Base):
    """Log de uso das LLMs para billing e analytics."""

    __tablename__ = "llm_usage_logs"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), nullable=False, index=True)
    provider_name = Column(String(50), nullable=False)
    model_name = Column(String(100), nullable=False)
    tokens_used = Column(Integer, default=0)
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    cost_usd = Column(String(20))  # Custo em USD
    request_type = Column(String(50))  # script_generation, title_generation, etc.
    response_time_ms = Column(Integer)
    success = Column(Boolean, default=True)
    error_message = Column(Text)
    request_metadata = Column(JSON)  # Dados adicionais
    created_at = Column(DateTime(timezone=True), server_default=func.now())
