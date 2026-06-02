"""Serviço híbrido de LLMs com suporte a múltiplos provedores BYOK."""
import json
import logging
import os
import time
import random
from typing import Any, Callable, Dict, List, Optional, Union
from enum import Enum
import hashlib
from cryptography.fernet import Fernet
import re
from datetime import datetime, timezone, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.llm_config import LLMProvider, UserLLMConfig, LLMUsageLog
from app.models.user import User

_PLATFORM_RUNPOD_CONFIG_ID = "__platform_runpod__"

logger = logging.getLogger(__name__)


class AllLLMProvidersFailedError(Exception):
    """
    Nenhuma configuração BYOK conseguiu completar a geração (ex.: Groq 429 em todas as tentativas).
    Handler HTTP traduz para 429/503 em vez de 500 genérico.
    """

    def __init__(self, message: str, *, original: Exception, configs_tried: int = 0):
        super().__init__(message)
        self.original = original
        self.configs_tried = configs_tried


# Limite para Gemini Vision: imagens > 2MB ou > 1536px podem causar INVALID_ARGUMENT
_VISION_MAX_BYTES = 2 * 1024 * 1024  # 2MB
_VISION_MAX_DIM = 1536


def _resize_image_for_vision(image_bytes: bytes, mime_type: str) -> tuple[bytes, str]:
    """Redimensiona/compacta imagem para evitar INVALID_ARGUMENT do Gemini Vision.
    Sempre converte para JPEG para máxima compatibilidade."""
    try:
        import io
        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes))
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        needs_resize = len(image_bytes) > _VISION_MAX_BYTES or w > _VISION_MAX_DIM or h > _VISION_MAX_DIM
        if needs_resize:
            ratio = min(_VISION_MAX_DIM / w, _VISION_MAX_DIM / h, 1.0)
            new_w, new_h = max(1, int(w * ratio)), max(1, int(h * ratio))
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        quality = 80
        while quality >= 50:
            buf.seek(0)
            buf.truncate(0)
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            if buf.tell() <= _VISION_MAX_BYTES:
                break
            quality -= 15
        return buf.getvalue(), "image/jpeg"
    except Exception as e:
        logger.warning("Failed to resize image for vision, using original: %s", e)
        return image_bytes, mime_type


class LLMProvider(Enum):
    """Enum de provedores LLM suportados."""
    OPENAI = "openai"
    GEMINI = "gemini"
    GROQ = "groq"
    ANTHROPIC = "anthropic"
    RUNPOD = "runpod"


class ErrorType(Enum):
    """Tipos de erro para tratamento diferenciado."""
    RATE_LIMIT = "rate_limit"
    AUTHENTICATION = "authentication"
    QUOTA_EXCEEDED = "quota_exceeded"
    TIMEOUT = "timeout"
    SERVER_ERROR = "server_error"
    UNKNOWN = "unknown"


# Pedidos curtos / baratos: se o usuário tiver BYOK Groq, tenta Groq antes dos outros
# (mantendo a ordem relativa entre configs Groq e entre não-Groq).
GROQ_PREFERRED_REQUEST_TYPES: frozenset[str] = frozenset(
    {
        "idea_generation",
        "content_ideas",
        "video_idea_one",
        "title_generation",
        "title_translation",
        "seed_viral_us",
        "ctr_predict",
        "ctr_advisor",
        "channel_model_titles",
        "channel_model_strategy",
        "discovery_faceless_classification",
        "seo_extraction",
        "light_completion",
    }
)

# Prompts grandes ou fluxos longos: não enviar primeiro ao Groq (evita 413 e modelos curtos).
GROQ_DEFERRED_REQUEST_TYPES: frozenset[str] = frozenset(
    {
        "script_generation",
        # Guia visual: JSON grande (muitas cenas); priorizar Gemini/OpenAI/etc. antes de Groq.
        "visual_script_generation",
        "thumbnail_ideas_generation",
        "visual_context",
        "visual_context_fallback",
        "script_mirroring",
        "script_mirroring_audit",
        "script_mirroring_expand",
        "outlier_processing",
    }
)


def reorder_visual_script_generation_queue(queue: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Uma única resposta com dezenas de cenas em JSON: prioriza provedores com orçamento de
    saída típico maior (Gemini / OpenAI / Anthropic antes de Groq / RunPod na mesma fila BYOK).
    Ordem estável entre linhas do mesmo provedor.
    """
    if not queue:
        return queue
    priority = {
        LLMProvider.GEMINI.value: 100,
        LLMProvider.OPENAI.value: 92,
        LLMProvider.ANTHROPIC.value: 88,
        LLMProvider.GROQ.value: 45,
        LLMProvider.RUNPOD.value: 20,
    }
    indexed = list(enumerate(queue))
    indexed.sort(
        key=lambda it: (-priority.get(str(it[1].get("provider") or ""), 0), it[0])
    )
    return [c for _, c in indexed]


def reorder_byok_queue_for_request_type(
    request_type: str,
    queue: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Ajusta a fila BYOK consoante o tipo de pedido.

    - Tarefas leves: configs Groq primeiro (se existirem); senão mantém a ordem do utilizador.
    - Tarefas pesadas: configs não-Groq primeiro; Groq só no fim (fallback).
    - Sem Groq na lista: devolve a mesma ordem.
    """
    if not queue:
        return queue
    rt = (request_type or "").strip().lower()
    groq_cfgs: List[Dict[str, Any]] = []
    other_cfgs: List[Dict[str, Any]] = []
    for c in queue:
        if c.get("provider") == LLMProvider.GROQ.value:
            groq_cfgs.append(c)
        else:
            other_cfgs.append(c)

    if rt in GROQ_PREFERRED_REQUEST_TYPES and groq_cfgs:
        return groq_cfgs + other_cfgs
    if rt in GROQ_DEFERRED_REQUEST_TYPES and groq_cfgs:
        if other_cfgs:
            return other_cfgs + groq_cfgs
        return groq_cfgs
    return list(queue)


def _coerce_custom_settings_enabled(raw: Any) -> bool:
    """Interpreta `custom_settings._enabled` (bool, string, etc.) como ligado/desligado."""
    if raw is None:
        return True
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return raw != 0
    s = str(raw).strip().lower()
    if s in ("false", "0", "no", "off"):
        return False
    if s in ("true", "1", "yes", "on", ""):
        return True
    return True


class HybridLLMService:
    """Serviço híbrido que gerencia múltiplos provedores LLM."""
    
    def __init__(self, db: Session, encryption_key: str):
        self.db = db
        
        # Validate and initialize encryption key
        if not encryption_key or encryption_key == "default-encryption-key-change-in-production":
            raise ValueError("Fernet key must be 32 url-safe base64-encoded bytes. Please set ENCRYPTION_KEY in your environment variables.")
        
        try:
            self.cipher_suite = Fernet(encryption_key.encode())
        except Exception as e:
            raise ValueError(f"Invalid Fernet key: {e}. Please generate a valid key with: python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'")
        
        self.providers_cache = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Inicializa configurações dos provedores."""
        try:
            # OpenAI (já existente no sistema)
            self.providers_cache[LLMProvider.OPENAI.value] = {
                "display_name": "OpenAI",
                "models": [
                    {"name": "gpt-4o", "free": False},
                    {"name": "gpt-4o-mini", "free": False},
                    {"name": "gpt-4-turbo", "free": False},
                    {"name": "gpt-3.5-turbo", "free": False}
                ],
                "max_tokens": 128000,  # GPT-4o suporta até 128k tokens
                "supports_streaming": True,
                "supports_functions": True
            }
            
            # Google Gemini
            self.providers_cache[LLMProvider.GEMINI.value] = {
                "display_name": "Google Gemini",
                "models": [
                    {"name": "gemini-3-flash-preview", "free": False},  # Mais recente / frontier
                    {"name": "gemini-2.5-flash", "free": False},        # Melhor custo-benefício
                    {"name": "gemini-2.5-pro", "free": False},          # Mais avançado
                    {"name": "gemini-2.0-flash", "free": False},        # 2ª geração estável
                ],
                "max_tokens": 1048576,
                "supports_streaming": True,
                "supports_functions": False,
                "base_url": "https://generativelanguage.googleapis.com"
            }
            
            # Groq
            self.providers_cache[LLMProvider.GROQ.value] = {
                "display_name": "Groq",
                "models": [
                    {"name": "llama-3.3-70b-versatile", "free": False},     # Pago
                    {"name": "llama-3.1-8b-instant", "free": False},        # Pago
                    {"name": "groq/compound", "free": True},                # GRÁTIS
                    {"name": "groq/compound-mini", "free": True},          # GRÁTIS
                    {"name": "meta-llama/llama-4-scout-17b-16e-instruct", "free": False},  # Pago
                    {"name": "meta-llama/llama-4-maverick-17b-128e-instruct", "free": False}, # Pago
                    {"name": "qwen/qwen3-32b", "free": False},               # Pago
                    {"name": "moonshotai/kimi-k2-instruct", "free": False},  # Pago
                    {"name": "openai/gpt-oss-20b", "free": False},           # Pago
                    {"name": "openai/gpt-oss-120b", "free": False},          # Pago
                    {"name": "whisper-large-v3", "free": False},             # Pago
                    {"name": "whisper-large-v3-turbo", "free": False}        # Pago
                ],
                "max_tokens": 131072,  # Groq suporta até 131k tokens
                "supports_streaming": True,
                "supports_functions": True,
                "base_url": "https://api.groq.com/openai/v1"
            }
            
            # Anthropic Claude
            self.providers_cache[LLMProvider.ANTHROPIC.value] = {
                "display_name": "Anthropic Claude",
                "models": [
                    {"name": "claude-3-5-sonnet-20241022", "free": False},
                    {"name": "claude-3-5-haiku-20241022", "free": False},
                    {"name": "claude-3-opus-20240229", "free": False},
                    {"name": "claude-3-sonnet-20240229", "free": False},
                    {"name": "claude-3-haiku-20240307", "free": False}
                ],
                "max_tokens": 200000,  # Claude 3.5 suporta até 200k tokens
                "supports_streaming": True,
                "supports_functions": True,
                "base_url": "https://api.anthropic.com"
            }

            # RunPod Serverless — Qwen 3 (geração) + IBM Granite (sanitização); ver docs/runpod_script_refinery.md
            self.providers_cache[LLMProvider.RUNPOD.value] = {
                "display_name": "RunPod (Qwen + Granite)",
                "models": [
                    {"name": "runpod-qwen3-granite-dual", "free": False},
                ],
                "max_tokens": 8192,
                "supports_streaming": False,
                "supports_functions": False,
                "base_url": "https://api.runpod.ai/v2",
            }
            
        except Exception as e:
            logger.error(f"Error initializing providers: {e}")
    
    def _categorize_error(self, error: Exception) -> ErrorType:
        """Categoriza o tipo de erro para tratamento diferenciado."""
        error_str = str(error).lower()

        # Gemini free tier / cota diária por modelo (RPD) — retry em segundos não adianta; não misturar com RPM.
        if any(
            marker in error_str
            for marker in (
                "generate_requests_per_day",
                "perdayperprojectpermodel",
                "generate_content_free_tier_requests",
            )
        ):
            return ErrorType.QUOTA_EXCEEDED

        # Authentication errors
        if any(keyword in error_str for keyword in [
            "unauthorized", "authentication", "invalid api key", 
            "401", "403", "forbidden"
        ]):
            return ErrorType.AUTHENTICATION

        # Quota/billing explícito (antes do 429 genérico)
        if any(keyword in error_str for keyword in [
            "payment required", "insufficient quota", "402", "usage limit",
        ]):
            return ErrorType.QUOTA_EXCEEDED

        # Rate limit (RPM / burst): retry pode ajudar. Não usar "quota exceeded" aqui — conflita com RPD acima.
        if any(keyword in error_str for keyword in [
            "rate limit", "rate_limit_exceeded", "too many requests",
            "429", "resource_exhausted", "request limit",
        ]):
            return ErrorType.RATE_LIMIT

        # Billing / quota genérico (mensagens sem 429)
        if any(keyword in error_str for keyword in [
            "quota", "billing",
        ]):
            return ErrorType.QUOTA_EXCEEDED
        
        # Timeout errors
        if any(keyword in error_str for keyword in [
            "timeout", "connection timeout", "read timeout",
            "connection error", "network"
        ]):
            return ErrorType.TIMEOUT
        
        # Server errors
        if any(keyword in error_str for keyword in [
            "500", "502", "503", "504", "internal server error",
            "service unavailable", "bad gateway"
        ]):
            return ErrorType.SERVER_ERROR
        
        return ErrorType.UNKNOWN
    
    def _extract_retry_after(self, error: Exception) -> Optional[int]:
        """Extrai o tempo de espera (segundos) de mensagens de rate limit."""
        error_str = str(error)
        
        # Procura por padrões como "Please try again in 5m45.6s"
        time_match = re.search(r'try again in (\d+m)?(\d+(?:\.\d+)?)s', error_str)
        if time_match:
            minutes = int(time_match.group(1).replace('m', '')) if time_match.group(1) else 0
            seconds = float(time_match.group(2))
            return int(minutes * 60 + seconds)
        
        # Padrão alternativo: "retry after (\d+)"
        retry_match = re.search(r'retry after (\d+)', error_str, re.IGNORECASE)
        if retry_match:
            return int(retry_match.group(1))

        # Gemini: "Please retry in 26.34297392s"
        gem_retry = re.search(
            r"please retry in (\d+(?:\.\d+)?)s", error_str, re.IGNORECASE
        )
        if gem_retry:
            return max(1, int(float(gem_retry.group(1))))
        
        return None
    
    def _should_retry_with_backoff(self, error_type: ErrorType, attempt: int) -> bool:
        """Determina se deve tentar novamente com backoff exponencial."""
        # Rate limits: tentar até 3 vezes com backoff
        if error_type == ErrorType.RATE_LIMIT:
            return attempt <= 3
        
        # Server errors: tentar até 2 vezes com backoff
        if error_type == ErrorType.SERVER_ERROR:
            return attempt <= 2
        
        # Timeout: tentar até 2 vezes com backoff
        if error_type == ErrorType.TIMEOUT:
            return attempt <= 2
        
        # Outros erros não devem ter retry com backoff
        return False
    
    def _calculate_backoff_delay(self, attempt: int, base_delay: float = 1.0, max_delay: float = 60.0) -> float:
        """Calcula delay com backoff exponencial + jitter."""
        # Exponential backoff: base_delay * (2 ^ attempt) + jitter
        delay = base_delay * (2 ** attempt)
        # Add jitter (±25%)
        jitter = delay * 0.25 * (random.random() * 2 - 1)
        delay = max(0, delay + jitter)
        return min(delay, max_delay)
    
    def get_available_providers(self) -> List[Dict[str, Any]]:
        """Retorna lista de provedores disponíveis para BYOK (RunPod é só plataforma/admin)."""
        return [
            {
                "name": provider,
                "display_name": config["display_name"],
                "models": config["models"],
                "max_tokens": config["max_tokens"],
                "supports_streaming": config["supports_streaming"],
                "supports_functions": config["supports_functions"],
            }
            for provider, config in self.providers_cache.items()
            if provider != LLMProvider.RUNPOD.value
        ]
    
    def encrypt_api_key(self, api_key: str) -> str:
        """Criptografa a chave de API."""
        return self.cipher_suite.encrypt(api_key.encode()).decode()
    
    def decrypt_api_key(self, encrypted_key: str) -> str:
        """Descriptografa a chave de API. Em caso de falha (chave rotacionada ou inválida), loga e relança."""
        try:
            return self.cipher_suite.decrypt(encrypted_key.encode()).decode()
        except Exception as e:
            logger.error(
                "BYOK decryption failed (invalid or rotated encryption key). "
                "User may need to re-enter API key in settings. Error: %s",
                e,
                exc_info=True,
            )
            raise
    
    @staticmethod
    def _normalize_config_name(name: Optional[str]) -> Optional[str]:
        if not name or not str(name).strip():
            return None
        return str(name).strip()[:100]

    def create_user_llm_config(
        self,
        user_id: str,
        provider: str,
        api_key: str,
        model: str,
        *,
        config_name: Optional[str] = None,
        custom_settings: Optional[Dict] = None,
    ) -> UserLLMConfig:
        """Cria uma nova configuração BYOK (várias por provedor)."""
        try:
            if str(provider or "").strip().lower() == LLMProvider.RUNPOD.value:
                raise ValueError(
                    "RunPod não pode ser cadastrado como BYOK. A chave da refinaria de roteiro "
                    "é definida no painel Admin (integração RunPod)."
                )
            encrypted_key = self.encrypt_api_key(api_key)
            max_ord = (
                self.db.query(func.max(UserLLMConfig.sort_order))
                .filter(
                    UserLLMConfig.user_id == user_id,
                    UserLLMConfig.is_active == True,
                )
                .scalar()
            )
            next_order = (int(max_ord) if max_ord is not None else -1) + 1
            config = UserLLMConfig(
                user_id=user_id,
                provider_id=provider,
                config_name=self._normalize_config_name(config_name),
                api_key=encrypted_key,
                model_name=model,
                sort_order=next_order,
                custom_settings=custom_settings,
            )
            self.db.add(config)
            self.db.commit()
            self.db.refresh(config)
            return config
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error creating user LLM config: {e}")
            raise

    def update_user_llm_config_from_patch(
        self, user_id: str, config_id: str, patch: Dict[str, Any]
    ) -> UserLLMConfig:
        """Atualiza só os campos presentes em `patch` (resultado de model_dump(exclude_unset=True))."""
        try:
            config = (
                self.db.query(UserLLMConfig)
                .filter(
                    UserLLMConfig.id == config_id,
                    UserLLMConfig.user_id == user_id,
                    UserLLMConfig.is_active == True,
                )
                .first()
            )
            if not config:
                raise ValueError("Config not found")
            if config.provider_id == LLMProvider.RUNPOD.value:
                raise ValueError(
                    "Configuração RunPod legada não pode ser editada; exclua e use outro provedor BYOK "
                    "ou RunPod da plataforma (Pro/Enterprise) se disponível."
                )
            if "provider" in patch and (patch["provider"] or "").strip():
                new_p = str(patch["provider"]).strip()
                if new_p.lower() == LLMProvider.RUNPOD.value:
                    raise ValueError("RunPod não é um provedor BYOK.")
                config.provider_id = new_p
            if "model" in patch and (patch["model"] or "").strip():
                config.model_name = str(patch["model"]).strip()
            if "api_key" in patch and patch["api_key"] and str(patch["api_key"]).strip():
                config.api_key = self.encrypt_api_key(str(patch["api_key"]).strip())
            if "config_name" in patch:
                config.config_name = self._normalize_config_name(patch["config_name"])
            if "custom_settings" in patch and patch["custom_settings"] is not None:
                merged = dict(config.custom_settings or {})
                merged.update(patch["custom_settings"])
                config.custom_settings = merged
            self.db.commit()
            self.db.refresh(config)
            return config
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error updating user LLM config: {e}")
            raise

    def save_user_llm_config(self, user_id: str, provider: str, api_key: str, model: str,
                             custom_settings: Optional[Dict] = None,
                             config_name: Optional[str] = None) -> UserLLMConfig:
        """Compat: sempre cria nova entrada (use update_user_llm_config para editar por id)."""
        return self.create_user_llm_config(
            user_id,
            provider,
            api_key,
            model,
            config_name=config_name,
            custom_settings=custom_settings,
        )
    
    def get_user_llm_configs(self, user_id: str) -> List[Dict[str, Any]]:
        """Retorna todas as configurações LLM do usuário (ativas e desativadas)."""
        try:
            configs = (
                self.db.query(UserLLMConfig)
                .filter(
                    UserLLMConfig.user_id == user_id,
                    UserLLMConfig.is_active == True,  # is_active=False = excluído
                )
                .order_by(UserLLMConfig.sort_order.asc(), UserLLMConfig.created_at.asc())
                .all()
            )

            result = []
            for config in configs:
                if config.provider_id == LLMProvider.RUNPOD.value:
                    continue
                provider_info = self.providers_cache.get(config.provider_id, {})
                settings = config.custom_settings or {}
                # is_enabled e is_primary são armazenados em custom_settings para evitar migração
                is_enabled = _coerce_custom_settings_enabled(settings.get("_enabled", True))
                is_primary = settings.get("_primary", False)
                result.append({
                    "id": str(config.id),
                    "provider": config.provider_id,
                    "sort_order": int(config.sort_order),
                    "display_name": provider_info.get("display_name", config.provider_id),
                    "config_name": getattr(config, "config_name", None),
                    "model": config.model_name,
                    "available_models": [model["name"] for model in provider_info.get("models", [])],
                    "custom_settings": {k: v for k, v in settings.items() if not k.startswith("_")},
                    "last_used_at": config.last_used_at,
                    "created_at": config.created_at,
                    "is_enabled": is_enabled,
                    "is_primary": is_primary,
                    "sort_order": int(getattr(config, "sort_order", 0) or 0),
                })

            return result

        except Exception as e:
            logger.error(f"Error getting user LLM configs: {e}")
            return []
    
    def get_user_api_key(self, user_id: str, config_id: str) -> str:
        """Retorna a API key descriptografada de uma configuração específica."""
        try:
            config = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.user_id == user_id,
                UserLLMConfig.id == config_id,
                UserLLMConfig.is_active == True
            ).first()
            
            if not config:
                raise ValueError("Config not found")
            
            return self.decrypt_api_key(config.api_key)
            
        except Exception as e:
            logger.error(
                "BYOK: failed to get user API key for user_id=%s config_id=%s (e.g. decryption failed): %s",
                user_id,
                config_id,
                e,
                exc_info=True,
            )
            raise
    
    def toggle_user_llm_config(self, user_id: str, config_id: str) -> Dict[str, Any]:
        """Ativa ou desativa um provider LLM sem excluí-lo. Retorna o estado novo."""
        try:
            config = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.id == config_id,
                UserLLMConfig.user_id == user_id,
                UserLLMConfig.is_active == True,
            ).first()
            if not config:
                raise ValueError("Config not found")
            settings = dict(config.custom_settings or {})
            current = settings.get("_enabled", True)
            settings["_enabled"] = not current
            config.custom_settings = settings
            self.db.commit()
            self.db.refresh(config)
            return {
                "id": config_id,
                "is_enabled": _coerce_custom_settings_enabled(settings["_enabled"]),
            }
        except Exception as e:
            logger.error(f"Error toggling LLM config: {e}")
            raise

    def delete_user_llm_config(self, user_id: str, config_id: str) -> bool:
        """Remove configuração LLM do usuário."""
        try:
            config = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.id == config_id,
                UserLLMConfig.user_id == user_id
            ).first()
            
            if config:
                config.is_active = False
                self.db.commit()
                return True
            
            return False
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error deleting user LLM config: {e}")
            return False
    
    def _config_is_enabled(self, config: "UserLLMConfig") -> bool:
        """Verifica se o provider está habilitado (não desativado pelo usuário)."""
        settings = config.custom_settings or {}
        return _coerce_custom_settings_enabled(settings.get("_enabled", True))

    def _config_is_primary(self, config: "UserLLMConfig") -> bool:
        """Verifica se o provider foi definido como padrão pelo usuário."""
        settings = config.custom_settings or {}
        return bool(settings.get("_primary", False))

    def _reassign_sort_orders(
        self, user_id: str, ordered_ids: List[str]
    ) -> List[UserLLMConfig]:
        """Atribui sort_order 0..n-1 conforme ordered_ids (sem commit). Ignora linhas RunPod legadas no BYOK."""
        all_cfgs = self.db.query(UserLLMConfig).filter(
            UserLLMConfig.user_id == user_id,
            UserLLMConfig.is_active == True,
        ).all()
        byok_cfgs = [c for c in all_cfgs if c.provider_id != LLMProvider.RUNPOD.value]
        id_set = {str(c.id) for c in byok_cfgs}
        if not id_set:
            raise ValueError("Nenhuma configuração ativa")
        if len(ordered_ids) != len(id_set) or set(ordered_ids) != id_set:
            raise ValueError(
                "ordered_ids deve conter exatamente os ids de todas as configurações ativas, sem duplicatas"
            )
        order_map = {oid: idx for idx, oid in enumerate(ordered_ids)}
        for c in byok_cfgs:
            c.sort_order = order_map[str(c.id)]
        for c in all_cfgs:
            if c.provider_id == LLMProvider.RUNPOD.value:
                c.sort_order = 9999
        return all_cfgs

    def reorder_user_llm_configs(self, user_id: str, ordered_ids: List[str]) -> None:
        """Persiste a ordem de tentativa BYOK. `ordered_ids` deve listar cada config ativa uma vez."""
        try:
            self._reassign_sort_orders(user_id, ordered_ids)
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error reordering LLM configs: {e}")
            raise

    def set_primary_llm_config(self, user_id: str, config_id: str) -> Dict[str, Any]:
        """Marca como padrão (badge) e coloca a config no topo da fila de uso (sort_order)."""
        try:
            all_configs = list(
                self.db.query(UserLLMConfig)
                .filter(
                    UserLLMConfig.user_id == user_id,
                    UserLLMConfig.is_active == True,
                )
                .order_by(UserLLMConfig.sort_order.asc(), UserLLMConfig.id.asc())
                .all()
            )
            all_configs = [c for c in all_configs if c.provider_id != LLMProvider.RUNPOD.value]
            ids = [str(c.id) for c in all_configs]
            if config_id not in ids:
                raise ValueError("Config not found")
            new_order = [config_id] + [i for i in ids if i != config_id]
            all_cfgs = self._reassign_sort_orders(user_id, new_order)
            target = None
            for c in all_cfgs:
                settings = dict(c.custom_settings or {})
                if str(c.id) == config_id:
                    settings["_primary"] = True
                    target = c
                else:
                    settings.pop("_primary", None)
                c.custom_settings = settings
            if not target:
                raise ValueError("Config not found")
            self.db.commit()
            self.db.refresh(target)
            return {"id": config_id, "is_primary": True}
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error setting primary LLM config: {e}")
            raise

    def get_primary_llm_config(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Primeira configuração habilitada na ordem definida pelo usuário (sort_order)."""
        try:
            candidates = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.user_id == user_id,
                UserLLMConfig.is_active == True
            ).order_by(UserLLMConfig.sort_order.asc(), UserLLMConfig.id.asc()).all()

            enabled = [c for c in candidates if self._config_is_enabled(c)]
            config = enabled[0] if enabled else None
            if not config:
                return None

            provider_info = self.providers_cache.get(config.provider_id, {})
            return {
                "config_id": str(config.id),
                "provider": config.provider_id,
                "api_key": self.decrypt_api_key(config.api_key),
                "model": config.model_name,
                "base_url": provider_info.get("base_url"),
                "custom_settings": config.custom_settings or {}
            }
            
        except Exception as e:
            logger.error(f"Error getting primary LLM config: {e}")
            return None

    def get_user_gemini_api_key(self, user_id: str) -> Optional[str]:
        """Retorna a API key Gemini do usuário (qualquer config Gemini habilitada) para uso no Motor E Pro."""
        for cfg in self._get_all_full_configs(user_id):
            if cfg.get("provider") == LLMProvider.GEMINI.value and cfg.get("api_key"):
                return cfg["api_key"]
        return None

    def get_user_groq_api_key(self, user_id: str) -> Optional[str]:
        """Retorna a API key Groq do usuário (qualquer config Groq habilitada) para Thumbnail Auto-Score / Vision."""
        for cfg in self._get_all_full_configs(user_id):
            if cfg.get("provider") == LLMProvider.GROQ.value and cfg.get("api_key"):
                return cfg["api_key"]
        return None

    def generate_content(
        self,
        user_id: str,
        prompt: str,
        request_type: str = "general",
        provider: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        *,
        connection_test_filter: bool = False,
        connection_test_config_id: Optional[str] = None,
        system_instruction: Optional[str] = None,
        preferred_llm_config_id: Optional[str] = None,
        use_platform_runpod: bool = False,
        allow_platform_runpod: bool = False,
        accept_llm_result: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> Dict[str, Any]:
        """
        Gera conteúdo usando as LLMs BYOK do usuário.

        A fila base segue `sort_order`. Em seguida, `request_type` pode reordenar:
        tarefas leves (ideias, títulos, SEO, CTR, …) colocam Groq à frente se existir BYOK Groq;
        tarefas pesadas (roteiro, espelho, contexto visual, outlier_processing) tentam não-Groq primeiro
        e deixam Groq como fallback no fim (reduz 413 e uso indevido em prompts grandes).

        `connection_test_filter=True`: não reordena; só filtra o cartão a testar.
        `connection_test_config_id`: com o filtro acima, restringe a uma linha BYOK por id.
        `preferred_llm_config_id`: para roteiros, tenta primeiro essa config BYOK (uuid).
        `use_platform_runpod` + `allow_platform_runpod`: insere RunPod da plataforma (chave admin) no topo.

        `accept_llm_result`: se definido, após resposta bem-sucedida de um BYOK, se devolver False
        tenta o próximo cartão (ex.: JSON truncado / poucas cenas). Se ninguém passar, levanta
        `AllLLMProvidersFailedError` — não há resultado parcial.

        Args:
            max_tokens: Tokens máximos (opcional)
            temperature: Temperatura de geração

        Returns:
            Dict com conteúdo gerado e metadados
        """
        start_time = time.time()

        def _run_with_config(cfg: Dict) -> Dict[str, Any]:
            prov = cfg["provider"]
            if prov == LLMProvider.OPENAI.value:
                return self._generate_openai_content(
                    cfg, prompt, max_tokens, temperature, system_instruction=system_instruction
                )
            elif prov == LLMProvider.GEMINI.value:
                return self._generate_gemini_content(
                    cfg, prompt, max_tokens, temperature, system_instruction=system_instruction
                )
            elif prov == LLMProvider.GROQ.value:
                return self._generate_groq_content(
                    cfg, prompt, max_tokens, temperature, system_instruction=system_instruction
                )
            elif prov == LLMProvider.ANTHROPIC.value:
                return self._generate_anthropic_content(
                    cfg, prompt, max_tokens, temperature, system_instruction=system_instruction
                )
            elif prov == LLMProvider.RUNPOD.value:
                return self._generate_runpod_content(
                    cfg,
                    prompt,
                    max_tokens,
                    temperature,
                    system_instruction=system_instruction,
                    request_type=request_type,
                )
            else:
                raise ValueError(f"Unsupported provider: {prov}")

        def _run_with_retry(cfg: Dict) -> Dict[str, Any]:
            """Executa com retry para erros recuperáveis (rate limit, server error, timeout)."""
            for attempt in range(4):  # Máximo 4 tentativas (0, 1, 2, 3)
                try:
                    return _run_with_config(cfg)
                except Exception as attempt_exc:
                    error_type = self._categorize_error(attempt_exc)
                    
                    # Se não deve retry com backoff, propagar erro imediatamente
                    if not self._should_retry_with_backoff(error_type, attempt):
                        raise attempt_exc
                    
                    # Para rate limits, pular direto para o próximo provider sem esperar muito
                    if error_type == ErrorType.RATE_LIMIT:
                        retry_after = self._extract_retry_after(attempt_exc)
                        if retry_after and retry_after > 300:  # Se esperar mais de 5 minutos, pular
                            logger.warning(
                                "Rate limit muito longo para %s / %s (%d segundos). Pulando para próximo provider",
                                cfg.get("provider"), cfg.get("model"), retry_after
                            )
                            raise attempt_exc
                    
                    # Para rate limits, verificar se temos um tempo específico de espera
                    if error_type == ErrorType.RATE_LIMIT:
                        retry_after = self._extract_retry_after(attempt_exc)
                        if retry_after:
                            delay = retry_after
                            logger.warning(
                                "Rate limit detected for %s / %s. Waiting %d seconds as suggested by API",
                                cfg.get("provider"), cfg.get("model"), delay
                            )
                        else:
                            delay = self._calculate_backoff_delay(attempt)
                            logger.warning(
                                "Rate limit detected for %s / %s. Retrying in %.2f seconds (attempt %d)",
                                cfg.get("provider"), cfg.get("model"), delay, attempt + 1
                            )
                    else:
                        # Para outros erros recuperáveis, usar backoff padrão
                        delay = self._calculate_backoff_delay(attempt)
                        logger.warning(
                            "Recoverable error (%s) for %s / %s. Retrying in %.2f seconds (attempt %d): %s",
                            error_type.value, cfg.get("provider"), cfg.get("model"), delay, attempt + 1, attempt_exc
                        )
                    
                    # Esperar antes da próxima tentativa
                    time.sleep(delay)
                    continue
            
            # Se chegou aqui, todas as tentativas falharam
            raise Exception(f"All retry attempts failed for {cfg.get('provider')} / {cfg.get('model')}")

        try:
            # Ordem base: sort_order do usuário; depois `reorder_byok_queue_for_request_type` (exceto teste BYOK).
            queue = self._get_ordered_full_configs_for_generation(user_id)
            if connection_test_filter:
                if not (provider and model):
                    raise ValueError(
                        "Teste de conexão requer provedor e modelo para escolher a config certa."
                    )
                p, m = str(provider).strip(), str(model).strip()
                filtered = [
                    c for c in queue if c.get("provider") == p and c.get("model") == m
                ]
                cid = (connection_test_config_id or "").strip()
                if cid:
                    cid_norm = cid.lower()
                    filtered = [
                        c for c in filtered if str(c.get("config_id") or "").lower() == cid_norm
                    ]
                    if not filtered:
                        raise ValueError(
                            f"Nenhuma configuração ativa para {p} / {m} com id={cid}. "
                            "Confirme o cartão certo ou que a chave não está desativada."
                        )
                if not filtered:
                    raise ValueError(
                        f"Nenhuma configuração ativa para {p} / {m}. "
                        "Guarde e ative a chave em Configurações antes de testar."
                    )
                queue = filtered
            else:
                queue = reorder_byok_queue_for_request_type(request_type, queue)
                if (request_type or "").strip().lower() in (
                    "visual_script_generation",
                    "thumbnail_ideas_generation",
                ):
                    queue = reorder_visual_script_generation_queue(queue)

            if not connection_test_filter:
                if use_platform_runpod and allow_platform_runpod:
                    from app.services.video_runpod_integration_service import (
                        resolve_platform_script_runpod_llm_config,
                    )

                    plat = resolve_platform_script_runpod_llm_config(self.db)
                    if plat:
                        tail = [
                            c
                            for c in queue
                            if str(c.get("config_id") or "") != _PLATFORM_RUNPOD_CONFIG_ID
                        ]
                        queue = [plat] + tail
                else:
                    pref = (preferred_llm_config_id or "").strip().lower()
                    if pref:
                        match = next(
                            (
                                c
                                for c in queue
                                if str(c.get("config_id") or "").lower() == pref
                            ),
                            None,
                        )
                        if match:
                            queue = [match] + [
                                c
                                for c in queue
                                if str(c.get("config_id") or "").lower() != pref
                            ]

            if not queue:
                raise ValueError(
                    "Nenhuma LLM configurada: cadastre pelo menos um provedor em Configurações (BYOK) "
                    "e mantenha-o ativado. A ordem de tentativa segue a lista de prioridade das chaves."
                )

            # Diagnóstico: muitas linhas no DB mas poucas na fila = toggle desligado, chave vazia ou decrypt falhou.
            try:
                raw_active = (
                    self.db.query(func.count(UserLLMConfig.id))
                    .filter(
                        UserLLMConfig.user_id == user_id,
                        UserLLMConfig.is_active == True,
                    )
                    .scalar()
                )
                raw_active = int(raw_active or 0)
                if raw_active > len(queue):
                    logger.warning(
                        "BYOK fila incompleta: user_id=%s tem %d user_llm_configs ativas no banco, "
                        "mas só %d entram na geração (custom_settings._enabled=false, api_key vazia, "
                        "ou falha ao descriptografar — confira ENCRYPTION_KEY igual à da API).",
                        user_id,
                        raw_active,
                        len(queue),
                    )
            except Exception as diag_exc:
                logger.debug("BYOK fila diagnóstico ignorado: %s", diag_exc)

            last_exc: Optional[Exception] = None
            result: Optional[Dict[str, Any]] = None
            used_config: Optional[Dict[str, Any]] = None
            configs_tried = 0
            quality_rejections = 0

            for cfg in queue:
                configs_tried += 1
                try:
                    cand = _run_with_retry(cfg)
                    body = (cand.get("content") or "").strip()
                    if not body:
                        # Gemini (thinking / safety) e outros podem devolver candidato sem texto visível.
                        logger.warning(
                            "LLM retornou corpo vazio; tentando próximo BYOK na fila: %s / %s",
                            cfg.get("provider"),
                            cfg.get("model"),
                        )
                        raise ValueError(
                            f"LLM retornou resposta vazia (provider={cfg.get('provider')}, model={cfg.get('model')})"
                        )
                    if accept_llm_result is not None and not accept_llm_result(cand):
                        quality_rejections += 1
                        logger.info(
                            "LLM resultado rejeitado pelo filtro de qualidade; próximo BYOK: %s / %s",
                            cfg.get("provider"),
                            cfg.get("model"),
                        )
                        continue
                    result = cand
                    used_config = cfg
                    if last_exc is not None:
                        logger.info(
                            "LLM OK após falhas anteriores: %s / %s",
                            cfg.get("provider"),
                            cfg.get("model"),
                        )
                    break
                except Exception as attempt_exc:
                    last_exc = attempt_exc
                    error_type = self._categorize_error(attempt_exc)
                    
                    # Log diferenciado por tipo de erro
                    if error_type == ErrorType.RATE_LIMIT:
                        logger.warning(
                            "LLM %s / %s atingiu rate limit mesmo após retries; tentando próximo provider",
                            cfg.get("provider"), cfg.get("model")
                        )
                    elif error_type in [ErrorType.AUTHENTICATION, ErrorType.QUOTA_EXCEEDED]:
                        logger.error(
                            "LLM %s / %s tem problema de auth/quota; pulando para próximo provider",
                            cfg.get("provider"), cfg.get("model")
                        )
                    else:
                        logger.warning(
                            "LLM %s / %s falhou; tentando próxima config cadastrada: %s",
                            cfg.get("provider"), cfg.get("model"), attempt_exc
                        )
                    continue

            if result is None or used_config is None:
                if quality_rejections > 0 and last_exc is None:
                    raise AllLLMProvidersFailedError(
                        "Nenhum provedor LLM (BYOK) devolveu cenas suficientes para este pedido (filtro de "
                        "qualidade). Adicione ou priorize modelos com saída JSON longa (ex.: Gemini, OpenAI) "
                        "em Configurações, ou tente de novo se foi truncamento intermitente.",
                        original=ValueError("llm_quality_gate_rejected"),
                        configs_tried=configs_tried,
                    )
                assert last_exc is not None
                hint = ""
                if configs_tried <= 1:
                    hint = (
                        " Só 1 cartão BYOK entrou na fila para este usuário: confira se as outras configs "
                        "estão ligadas na UI (não desativadas), se a ENCRYPTION_KEY da API descriptografa "
                        "todas as chaves gravadas, e se você está logado no usuário certo."
                    )
                tech = str(last_exc).strip() if last_exc else ""
                tech_suffix = f" Último erro técnico: {tech[:1500]}" if tech else ""
                msg = (
                    f"Todos os {configs_tried} provedor(es) LLM (BYOK) falharam.{hint} "
                    "Se usa só Groq: o limite diário (RPD) pode ter sido atingido. "
                    "Se usa só Gemini no free tier: há limite diário de pedidos por modelo — "
                    "adicione outro provedor, outra chave/projeto ou faturamento no Google AI."
                    f"{tech_suffix}"
                )
                raise AllLLMProvidersFailedError(
                    msg,
                    original=last_exc,
                    configs_tried=configs_tried,
                ) from last_exc

            # Calcular métricas
            response_time = int((time.time() - start_time) * 1000)

            # Log de uso
            self._log_usage(
                user_id=user_id,
                provider=used_config["provider"],
                model=used_config["model"],
                request_type=request_type,
                response_time=response_time,
                success=True,
                metadata=result.get("metadata", {})
            )

            cid_used = str(used_config.get("config_id") or "")
            if cid_used and not cid_used.startswith("__"):
                self._update_last_used(cid_used)

            return {
                "content": result["content"],
                "provider": used_config["provider"],
                "model": used_config["model"],
                "config_id": str(used_config["config_id"]),
                "tokens_used": result.get("tokens_used", 0),
                "response_time_ms": response_time,
                "cost_usd": result.get("cost_usd", "0.00")
            }

        except AllLLMProvidersFailedError:
            raise
        except Exception as e:
            response_time = int((time.time() - start_time) * 1000)

            # Log de erro
            self._log_usage(
                user_id=user_id,
                provider=provider or "unknown",
                model=model or "unknown",
                request_type=request_type,
                response_time=response_time,
                success=False,
                error_message=str(e)
            )

            logger.error(f"Error generating content: {e}")
            raise
    
    def _default_chat_system_message(self) -> str:
        return (
            "Você é um assistente especialista em conteúdo para YouTube. "
            "Responda sempre em português do Brasil, de forma clara, direta e bem estruturada. "
            "Siga rigorosamente o formato solicitado pelo usuário."
        )

    def _generate_openai_content(
        self,
        config: Dict,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
        *,
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Gera conteúdo usando OpenAI."""
        try:
            from openai import OpenAI
            
            client = OpenAI(api_key=config["api_key"])
            system_msg = (
                (system_instruction or "").strip() or self._default_chat_system_message()
            )
            response = client.chat.completions.create(
                model=config["model"],
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=max_tokens or 2000,
                temperature=temperature,
            )

            content = response.choices[0].message.content
            tokens_used = response.usage.total_tokens if response.usage else 0

            return {
                "content": content,
                "tokens_used": tokens_used,
                "cost_usd": self._calculate_openai_cost(config["model"], tokens_used),
                "metadata": {
                    "finish_reason": response.choices[0].finish_reason
                }
            }
            
        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            raise
    
    # Mapeamento de modelos Gemini descontinuados para equivalentes atuais
    _GEMINI_MODEL_ALIASES: dict = {
        "gemini-1.5-flash":     "gemini-2.5-flash",
        "gemini-1.5-pro":       "gemini-2.5-pro",
        "gemini-1.0-pro":       "gemini-2.0-flash",
        "gemini-pro":           "gemini-2.0-flash",
        "gemini-2.0-flash-exp": "gemini-2.0-flash",
        "gemini-pro-vision":    "gemini-2.5-flash",
    }

    @staticmethod
    def _gemini_response_text(response: object) -> str:
        """
        Texto visível da resposta Gemini. Em modelos 2.5+ com thinking, `.text` pode vir vazio
        mesmo com candidatos válidos — junta partes de texto do primeiro candidato.
        """
        text = getattr(response, "text", None)
        if isinstance(text, str) and text.strip():
            return text
        chunks: list[str] = []
        try:
            candidates = getattr(response, "candidates", None) or []
            if not candidates:
                return ""
            # Alguns modelos devolvem o 1º candidato só com "thought"; percorrer todos.
            for cand in candidates:
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) if content else None
                if not parts:
                    continue
                for part in parts:
                    if getattr(part, "thought", False):
                        continue
                    pt = getattr(part, "text", None)
                    if isinstance(pt, str) and pt.strip():
                        chunks.append(pt.strip())
                if chunks:
                    break
        except (TypeError, AttributeError, IndexError):
            return ""
        return "\n".join(chunks) if chunks else ""

    def _generate_gemini_content(
        self,
        config: Dict,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
        *,
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Gera conteúdo usando Google Gemini (SDK google-genai)."""
        try:
            from google import genai

            model_name = self._GEMINI_MODEL_ALIASES.get(config["model"], config["model"])
            client = genai.Client(api_key=config["api_key"])

            # Gemini 2.5+ usa "thinking tokens" internos que consomem parte do max_output_tokens.
            # O SDK atual (google-genai) não permite desativar thinking via thinking_budget.
            # Compensamos reservando tokens extras para o pensamento além do output desejado.
            is_thinking_model = any(m in model_name for m in ("2.5", "3-flash", "3.1"))
            # Modelos thinking consomem ~4000-6000 tokens internos de pensamento.
            # Definimos o orçamento total = tokens desejados + margem para thinking.
            desired_output = max(max_tokens or 2048, 2048)
            output_budget = (desired_output + 6000) if is_thinking_model else desired_output

            cfg_kwargs: Dict[str, Any] = {
                "max_output_tokens": output_budget,
                "temperature": temperature,
            }
            sys_inst = (system_instruction or "").strip()
            if sys_inst:
                cfg_kwargs["system_instruction"] = sys_inst

            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=genai.types.GenerateContentConfig(**cfg_kwargs),
            )

            content = self._gemini_response_text(response) or ""
            tokens_used = (response.usage_metadata.total_token_count
                           if hasattr(response, 'usage_metadata') and response.usage_metadata 
                           else int(len(content.split()) * 1.3))

            return {
                "content": content,
                "tokens_used": int(tokens_used),
                "cost_usd": self._calculate_gemini_cost(config["model"], tokens_used),
                "metadata": {
                    "finish_reason": (response.candidates[0].finish_reason
                                      if hasattr(response, 'candidates') and response.candidates 
                                      else "unknown")
                }
            }

        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            raise

    def _generate_gemini_content_vision(
        self,
        config: Dict,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
    ) -> Dict[str, Any]:
        """Gera conteúdo usando Gemini Vision (imagem + texto)."""
        try:
            import base64
            from google.generativeai import genai
            from google.generativeai import types

            model_name = self._GEMINI_MODEL_ALIASES.get(config["model"], config["model"])
            client = genai.Client(api_key=config["api_key"])

            is_thinking_model = any(m in model_name for m in ("2.5", "3-flash", "3.1"))
            thinking_cfg = types.ThinkingConfig(includeThoughts=False) if is_thinking_model else None
            desired_output = max(max_tokens or 1024, 512)
            output_budget = (desired_output + 6000) if is_thinking_model else desired_output

            # Usar Part.from_bytes (formato recomendado pelo SDK) ou fallback para inline_data
            try:
                image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
                text_part = types.Part.from_text(text=prompt)
                contents = [types.Content(role="user", parts=[image_part, text_part])]
            except (TypeError, AttributeError):
                b64 = base64.standard_b64encode(image_bytes).decode("ascii")
                contents = [{"role": "user", "parts": [{"inline_data": {"mime_type": mime_type, "data": b64}}, {"text": prompt}]}]

            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    max_output_tokens=output_budget,
                    temperature=temperature,
                    thinking_config=thinking_cfg,
                    system_instruction=(
                        "Você é um especialista em thumbnails e CTR para YouTube. "
                        "Responda sempre em português do Brasil. Siga rigorosamente o formato JSON solicitado."
                    ),
                ),
            )

            content = response.text or ""
            tokens_used = (
                response.usage_metadata.total_token_count
                if response.usage_metadata
                else int(len(content.split()) * 1.3)
            )

            return {
                "content": content,
                "tokens_used": int(tokens_used),
                "cost_usd": self._calculate_gemini_cost(config["model"], tokens_used),
                "metadata": {
                    "finish_reason": (
                        response.candidates[0].finish_reason if response.candidates else "unknown"
                    )
                },
            }
        except Exception as e:
            logger.error(f"Gemini vision generation error: {e}")
            raise

    def generate_content_vision(
        self,
        user_id: str,
        image_url: str,
        prompt: str,
        request_type: str = "ctr_predict",
        max_tokens: int = 600,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """
        Gera conteúdo com análise de imagem (Gemini Vision). Requer LLM primário Gemini.
        Aceita image_url como URL HTTP(s) ou data URL (data:image/...;base64,...).
        """
        import base64
        import re

        mime_type = "image/jpeg"
        image_bytes: bytes

        if (image_url or "").strip().startswith("data:"):
            # Data URL (base64) — evita "URL too long" e não precisa de fetch
            match = re.match(r"data:([^;]+)(?:;base64)?,(.+)", image_url.strip(), re.DOTALL)
            if not match:
                raise ValueError("Data URL de imagem inválida.")
            mime_type = (match.group(1) or "image/jpeg").strip().lower()
            if mime_type not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
                mime_type = "image/jpeg"
            b64 = match.group(2)
            try:
                image_bytes = base64.b64decode(b64, validate=True)
            except Exception as e:
                logger.error(f"Failed to decode base64 image for vision: {e}")
                raise ValueError("Imagem em base64 inválida.") from e
            if not image_bytes:
                raise ValueError("Imagem vazia.")
        else:
            # URL HTTP(s) — download
            import httpx
            try:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.get(image_url)
                resp.raise_for_status()
                image_bytes = resp.content
            except Exception as e:
                logger.error(f"Failed to fetch image for vision: {e}")
                raise ValueError(f"Não foi possível baixar a imagem: {e}") from e
            if image_url.lower().endswith(".png"):
                mime_type = "image/png"
            elif image_url.lower().endswith(".webp"):
                mime_type = "image/webp"

        config = self.get_primary_llm_config(user_id)
        if not config:
            raise ValueError("Nenhuma LLM configurada. Configure o Gemini para usar o Simulador de CTR.")
        if config["provider"] != LLMProvider.GEMINI.value:
            raise ValueError(
                "O Simulador de CTR (Motor G) usa análise visual. Selecione o Gemini como LLM principal nas configurações."
            )

        # Redimensionar/compactar se a imagem for grande (Gemini pode falhar com INVALID_ARGUMENT)
        image_bytes, mime_type = _resize_image_for_vision(image_bytes, mime_type)

        start_time = time.time()
        result = self._generate_gemini_content_vision(
            config, image_bytes, mime_type, prompt, max_tokens, temperature
        )
        response_time = int((time.time() - start_time) * 1000)

        self._log_usage(
            user_id=user_id,
            provider=config["provider"],
            model=config["model"],
            request_type=request_type,
            response_time=response_time,
            success=True,
            metadata=result.get("metadata", {}),
        )
        self._update_last_used(config["config_id"])

        return {
            "content": result["content"],
            "provider": config["provider"],
            "model": config["model"],
            "tokens_used": result.get("tokens_used", 0),
            "response_time_ms": response_time,
        }

    @staticmethod
    def _groq_max_request_chars(model_name: str) -> int:
        """
        Limite conservador de caracteres (system + user) para evitar HTTP 413 na Groq.
        Modelos compound tendem a limites mais baixos no gateway.
        """
        m = (model_name or "").lower()
        if "compound" in m:
            return int(os.environ.get("GROQ_COMPOUND_MAX_REQUEST_CHARS", "96000"))
        return int(os.environ.get("GROQ_MAX_REQUEST_CHARS", "240000"))

    def _shrink_messages_for_groq(
        self, system_msg: str, user_prompt: str, model_name: str
    ) -> tuple[str, str]:
        """Encaixa system+user no teto da Groq; preserva início e fim do user (instruções finais)."""
        cap = self._groq_max_request_chars(model_name)
        sep = (
            "\n\n[… trecho omitido: pedido excedeu o limite de tamanho da API Groq; "
            "usa o contexto acima e abaixo e cumpre a mesma tarefa.]\n\n"
        )
        s = (system_msg or "").strip()
        u = user_prompt or ""
        orig = len(s) + len(u)
        if orig <= cap:
            return s, u

        # 1) System: guarda só o início do contrato (regras de nicho/idioma costumam vir primeiro).
        max_sys = min(len(s), max(2500, int(cap * 0.22)))
        if len(s) > max_sys:
            s = s[:max_sys] + "\n[… contract truncado (limite Groq) …]\n"

        budget = cap - len(s) - len(sep) - 64
        if len(u) <= budget:
            logger.warning(
                "Groq: só system encolhido (model=%s cap=%d orig=%d).",
                model_name,
                cap,
                orig,
            )
            return s, u

        head = max(2500, int(budget * 0.45))
        tail = budget - head - len(sep)
        if tail < 2500:
            tail = 2500
            head = max(2000, budget - tail - len(sep))
        u2 = u[:head] + sep + u[-tail:]
        logger.warning(
            "Groq: truncado head+tail (model=%s cap=%d orig=%d novo=%d)",
            model_name,
            cap,
            orig,
            len(s) + len(u2),
        )
        return s, u2

    def _generate_groq_content(
        self,
        config: Dict,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
        *,
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Gera conteúdo usando Groq (API compatível com OpenAI)."""
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=config["api_key"],
                base_url=config["base_url"]
            )
            system_msg = (
                (system_instruction or "").strip() or self._default_chat_system_message()
            )
            system_msg, user_body = self._shrink_messages_for_groq(
                system_msg, prompt or "", config.get("model") or ""
            )
            response = client.chat.completions.create(
                model=config["model"],
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": user_body},
                ],
                max_tokens=max_tokens or 2000,
                temperature=temperature,
            )
            
            content = response.choices[0].message.content
            if content is None:
                content = ""
            tokens_used = response.usage.total_tokens if response.usage else 0
            
            return {
                "content": content,
                "tokens_used": tokens_used,
                "cost_usd": self._calculate_groq_cost(config["model"], tokens_used),
                "metadata": {
                    "finish_reason": response.choices[0].finish_reason
                }
            }
            
        except Exception as e:
            logger.error(f"Groq generation error: {e}")
            raise
    
    def _generate_anthropic_content(
        self,
        config: Dict,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
        *,
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Gera conteúdo usando Anthropic Claude."""
        try:
            import anthropic
            
            client = anthropic.Anthropic(api_key=config["api_key"])
            sys_inst = (system_instruction or "").strip() or None
            kwargs: Dict[str, Any] = {
                "model": config["model"],
                "max_tokens": max_tokens or 1000,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if sys_inst:
                kwargs["system"] = sys_inst
            response = client.messages.create(**kwargs)
            
            content = response.content[0].text
            tokens_used = response.usage.input_tokens + response.usage.output_tokens
            
            return {
                "content": content,
                "tokens_used": tokens_used,
                "cost_usd": self._calculate_anthropic_cost(config["model"], tokens_used),
                "metadata": {
                    "stop_reason": response.stop_reason
                }
            }
            
        except Exception as e:
            logger.error(f"Anthropic generation error: {e}")
            raise

    def _generate_runpod_content(
        self,
        config: Dict,
        prompt: str,
        max_tokens: Optional[int],
        temperature: float,
        *,
        system_instruction: Optional[str] = None,
        request_type: str = "general",
    ) -> Dict[str, Any]:
        """Gera texto via RunPod (Qwen + Granite opcional). A API key BYOK é o Bearer RunPod."""
        try:
            from app.core.config import settings
            from app.llm.application.niche_dna_service import (
                extract_niche_descriptor_from_system_instruction,
            )
            from app.llm.infrastructure.runpod_dual_pass_adapter import RunPodDualPassScriptAdapter

            custom = config.get("custom_settings") or {}
            is_connection_test = (request_type or "").strip().lower() == "connection_test"
            qwen_ep = str(
                custom.get("runpod_qwen_endpoint_id")
                or custom.get("qwen_endpoint_id")
                or settings.runpod_script_qwen_endpoint_id
            ).strip()
            granite_ep = str(
                custom.get("runpod_granite_endpoint_id")
                or custom.get("granite_endpoint_id")
                or settings.runpod_script_granite_endpoint_id
            ).strip()
            dual = custom.get("runpod_dual_pass")
            if dual is None:
                dual = settings.runpod_script_dual_pass
            # "Testar conexão": apenas valida Qwen — Granite instruct costuma falhar ou devolver vazio em prompt mínimo.
            if is_connection_test:
                dual = False
            use_runsync = custom.get("runpod_use_runsync")
            if use_runsync is None:
                use_runsync = settings.runpod_script_use_runsync
            runsync_wait = int(
                custom.get("runpod_runsync_wait_ms", settings.runpod_script_runsync_wait_ms)
            )
            http_timeout = float(
                custom.get("runpod_http_timeout_seconds", settings.runpod_script_http_timeout_seconds)
            )
            if is_connection_test:
                runsync_wait = min(runsync_wait, 120000)
                http_timeout = min(http_timeout, 120.0)
            q_top_p = float(custom.get("runpod_qwen_top_p", settings.runpod_script_qwen_top_p))
            q_top_k = int(custom.get("runpod_qwen_top_k", settings.runpod_script_qwen_top_k))
            g_temp = float(custom.get("runpod_granite_temperature", settings.runpod_script_granite_temperature))
            g_top_p = float(custom.get("runpod_granite_top_p", settings.runpod_script_granite_top_p))
            poll_iv = float(custom.get("runpod_poll_interval_seconds", settings.runpod_script_poll_interval_seconds))
            poll_to = float(custom.get("runpod_poll_timeout_seconds", settings.runpod_script_poll_timeout_seconds))
            explicit_dna = custom.get("niche_dna_key") or custom.get("runpod_niche_dna_key")
            niche_desc = extract_niche_descriptor_from_system_instruction(system_instruction)
            q_temp = float(custom.get("runpod_qwen_temperature", min(float(temperature), 0.5)))

            serverless_base = str(
                custom.get("runpod_serverless_api_base_url")
                or settings.runpod_serverless_api_base_url
            ).strip() or str(settings.runpod_serverless_api_base_url).strip()

            adapter = RunPodDualPassScriptAdapter(
                api_key=config["api_key"],
                serverless_base_url=serverless_base,
                qwen_endpoint_id=qwen_ep,
                granite_endpoint_id=granite_ep,
                dual_pass=bool(dual),
                use_runsync=bool(use_runsync),
                runsync_wait_ms=runsync_wait,
                http_timeout_seconds=http_timeout,
                qwen_top_p=q_top_p,
                qwen_top_k=q_top_k,
                granite_temperature=g_temp,
                granite_top_p=g_top_p,
                poll_interval_seconds=poll_iv,
                poll_timeout_seconds=poll_to,
            )
            text, meta = adapter.complete(
                user_prompt=prompt,
                system_instruction=system_instruction,
                niche_descriptor=niche_desc,
                explicit_dna_key=str(explicit_dna).strip() if explicit_dna else None,
                max_tokens=int(max_tokens or 4000),
                qwen_temperature=q_temp,
            )
            approx_tokens = max(1, int(len(text.split()) * 4))
            return {
                "content": text,
                "tokens_used": approx_tokens,
                "cost_usd": "0.00",
                "metadata": {"runpod": meta, "finish_reason": "runpod_dual_pass"},
            }
        except Exception as e:
            logger.error(f"RunPod generation error: {e}")
            raise

    def _calculate_openai_cost(self, model: str, tokens: int) -> str:
        """Calcula custo OpenAI baseado no modelo e tokens."""
        # Preços aproximados por 1K tokens (input+output médio)
        pricing = {
            "gpt-4": 0.09,
            "gpt-4-turbo": 0.03,
            "gpt-3.5-turbo": 0.002
        }
        
        price_per_1k = pricing.get(model, 0.01)
        cost = (tokens / 1000) * price_per_1k
        return f"{cost:.6f}"
    
    def _calculate_gemini_cost(self, model: str, tokens: int) -> str:
        """Calcula custo Gemini baseado no modelo e tokens."""
        # Preços aproximados por 1K tokens (USD)
        pricing = {
            "gemini-3-flash-preview": 0.0003,
            "gemini-2.5-flash":       0.0003,
            "gemini-2.5-pro":         0.0025,
            "gemini-2.0-flash":       0.0001,
        }
        
        price_per_1k = pricing.get(model, 0.001)
        cost = (tokens / 1000) * price_per_1k
        return f"{cost:.6f}"
    
    def _calculate_groq_cost(self, model: str, tokens: int) -> str:
        """Calcula custo Groq baseado no modelo e tokens."""
        # Groq geralmente mais barato
        pricing = {
            "llama-3.1-70b-versatile": 0.0006,
            "llama-3.1-8b-instant": 0.00005,
            "mixtral-8x7b-32768": 0.0003
        }
        
        price_per_1k = pricing.get(model, 0.0001)
        cost = (tokens / 1000) * price_per_1k
        return f"{cost:.6f}"
    
    def _calculate_anthropic_cost(self, model: str, tokens: int) -> str:
        """Calcula custo Anthropic baseado no modelo e tokens."""
        # Preços aproximados por 1K tokens
        pricing = {
            "claude-3-opus-20240229": 0.075,
            "claude-3-sonnet-20240229": 0.015,
            "claude-3-haiku-20240307": 0.00025
        }
        
        price_per_1k = pricing.get(model, 0.01)
        cost = (tokens / 1000) * price_per_1k
        return f"{cost:.6f}"
    
    def _get_specific_config(self, user_id: str, provider: str, model: str) -> Optional[Dict]:
        """Obtém configuração específica de provedor/modelo (somente se habilitado)."""
        try:
            config = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.user_id == user_id,
                UserLLMConfig.provider_id == provider,
                UserLLMConfig.model_name == model,
                UserLLMConfig.is_active == True
            ).first()

            if not config or not self._config_is_enabled(config):
                return None
            
            provider_info = self.providers_cache.get(config.provider_id, {})
            return {
                "config_id": str(config.id),
                "provider": config.provider_id,
                "api_key": self.decrypt_api_key(config.api_key),
                "model": config.model_name,
                "base_url": provider_info.get("base_url"),
                "custom_settings": config.custom_settings or {}
            }
            
        except Exception as e:
            logger.error(f"Error getting specific config: {e}")
            return None
    
    def _get_all_full_configs(self, user_id: str) -> List[Dict[str, Any]]:
        """Retorna todas as configs habilitadas do usuário no formato completo (com api_key)."""
        try:
            configs = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.user_id == user_id,
                UserLLMConfig.is_active == True
            ).order_by(UserLLMConfig.sort_order.asc(), UserLLMConfig.id.asc()).all()
            result = []
            for c in configs:
                if c.provider_id == LLMProvider.RUNPOD.value:
                    continue
                if not self._config_is_enabled(c):
                    continue
                provider_info = self.providers_cache.get(c.provider_id, {})
                try:
                    api_key = self.decrypt_api_key(c.api_key)
                except Exception as dec_err:
                    logger.warning(
                        "BYOK decryption failed for user_id=%s config_id=%s, skipping config: %s",
                        user_id,
                        str(c.id),
                        dec_err,
                    )
                    continue
                result.append({
                    "config_id": str(c.id),
                    "provider": c.provider_id,
                    "config_name": getattr(c, "config_name", None),
                    "api_key": api_key,
                    "model": c.model_name,
                    "base_url": provider_info.get("base_url"),
                    "custom_settings": c.custom_settings or {},
                })
            return result
        except Exception as e:
            logger.error(f"Error listing full configs: {e}")
            return []

    def _get_ordered_full_configs_for_generation(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Fila de BYOK para generate_content: mesma ordem que o usuário definiu (sort_order).
        Sem duplicar config_id; ignora chave vazia.
        """
        all_cfgs = self._get_all_full_configs(user_id)
        if not all_cfgs:
            return []

        seen = set()
        out: List[Dict[str, Any]] = []
        for c in all_cfgs:
            cid = c.get("config_id")
            if not cid or cid in seen:
                continue
            if not (c.get("api_key") or "").strip():
                continue
            seen.add(str(cid))
            out.append(c)
        return out

    def _log_usage(self, user_id: str, provider: str, model: str, request_type: str,
                  response_time: int, success: bool, error_message: Optional[str] = None,
                  metadata: Optional[Dict] = None):
        """Registra uso da LLM para analytics."""
        try:
            usage_log = LLMUsageLog(
                user_id=user_id,
                provider_name=provider,
                model_name=model,
                request_type=request_type,
                response_time_ms=response_time,
                success=success,
                error_message=error_message,
                metadata=metadata
            )
            
            self.db.add(usage_log)
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Error logging usage: {e}")
    
    def _update_last_used(self, config_id: str):
        """Atualiza timestamp de último uso."""
        try:
            from datetime import datetime, timezone
            
            config = self.db.query(UserLLMConfig).filter(
                UserLLMConfig.id == config_id
            ).first()
            
            if config:
                config.last_used_at = datetime.now(timezone.utc)
                self.db.commit()
                
        except Exception as e:
            logger.error(f"Error updating last used: {e}")
    
    def get_usage_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Retorna estatísticas de uso do usuário."""
        try:
            from datetime import datetime, timezone, timedelta
            
            start_date = datetime.now(timezone.utc) - timedelta(days=days)
            
            logs = self.db.query(LLMUsageLog).filter(
                LLMUsageLog.user_id == user_id,
                LLMUsageLog.created_at >= start_date
            ).all()
            
            total_requests = len(logs)
            successful_requests = len([log for log in logs if log.success])
            total_tokens = sum([log.tokens_used for log in logs])
            total_cost = sum([float(log.cost_usd or "0") for log in logs])
            avg_response_time = sum([log.response_time_ms for log in logs]) / total_requests if total_requests > 0 else 0
            
            # Uso por provedor
            provider_usage = {}
            for log in logs:
                provider = log.provider_name
                if provider not in provider_usage:
                    provider_usage[provider] = {
                        "requests": 0,
                        "tokens": 0,
                        "cost": 0.0
                    }
                
                provider_usage[provider]["requests"] += 1
                provider_usage[provider]["tokens"] += log.tokens_used
                provider_usage[provider]["cost"] += float(log.cost_usd or "0")
            
            return {
                "period_days": days,
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "success_rate": (successful_requests / total_requests * 100) if total_requests > 0 else 0,
                "total_tokens": total_tokens,
                "total_cost_usd": f"{total_cost:.6f}",
                "avg_response_time_ms": int(avg_response_time),
                "provider_breakdown": provider_usage
            }
            
        except Exception as e:
            logger.error(f"Error getting usage stats: {e}")
            return {}
