"""Serviço de configurações de áudio TTS (BYOK) — múltiplas chaves por provedor."""
import json
import logging
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.models.audio_config import UserAudioConfig

logger = logging.getLogger(__name__)

AUDIO_PROVIDERS = {
    "elevenlabs": {
        "display_name": "ElevenLabs",
        "credentials_fields": ["api_key"],
        "voice_settings_fields": ["voice_id", "model_id", "stability", "similarity_boost", "speed"],
    },
    "aws_polly": {
        "display_name": "AWS Polly",
        "credentials_fields": ["access_key", "secret_key", "region"],
        "voice_settings_fields": [
            "voice_id",
            "engine",
            "use_ssml",
            "speech_rate",
            "sentence_pause_ms",
            "semicolon_pause_ms",
            "comma_pause_ms",
            "paragraph_pause_ms",
        ],
    },
    "noiz_ai": {
        "display_name": "Noiz.ai",
        "credentials_fields": ["api_key"],
        "voice_settings_fields": ["voice_id", "speed"],
    },
    "kokoro": {
        "display_name": "Kokoro (local, CPU/GPU)",
        "credentials_fields": ["device"],
        "voice_settings_fields": ["lang_code", "speed"],
    },
}


class AudioConfigService:
    """Gerencia configurações de áudio TTS do usuário (múltiplas por provedor)."""

    def __init__(self, db: Session, encryption_key: str):
        self.db = db
        if not encryption_key or encryption_key == "default-encryption-key-change-in-production":
            raise ValueError(
                "Fernet key must be set. Please set ENCRYPTION_KEY in your environment variables."
            )
        try:
            self.cipher_suite = Fernet(encryption_key.encode())
        except Exception as e:
            raise ValueError(f"Invalid Fernet key: {e}")

    def _encrypt_credentials(self, credentials: dict) -> str:
        """Criptografa credenciais (JSON) como string."""
        payload = json.dumps(credentials).encode()
        return self.cipher_suite.encrypt(payload).decode()

    def _decrypt_credentials(self, encrypted: str) -> dict:
        """Descriptografa credenciais."""
        try:
            data = self.cipher_suite.decrypt(encrypted.encode()).decode()
            return json.loads(data)
        except Exception as e:
            logger.error("BYOK audio decryption failed: %s", e, exc_info=True)
            raise

    def save_user_audio_config(
        self,
        user_id: str,
        provider_id: str,
        credentials: dict,
        display_name: Optional[str] = None,
        voice_id: Optional[str] = None,
        voice_settings: Optional[dict] = None,
        config_id: Optional[str] = None,
        update_credentials: bool = True,
    ) -> UserAudioConfig:
        """Cria ou atualiza configuração de áudio. Sempre permite múltiplas por provedor."""
        if config_id:
            config = (
                self.db.query(UserAudioConfig)
                .filter(
                    UserAudioConfig.id == config_id,
                    UserAudioConfig.user_id == user_id,
                )
                .first()
            )
            if config:
                if update_credentials and credentials:
                    config.credentials_encrypted = self._encrypt_credentials(credentials)
                if display_name is not None:
                    config.display_name = display_name
                if voice_id is not None:
                    config.voice_id = voice_id
                if voice_settings is not None:
                    config.voice_settings = voice_settings
                config.is_active = True
                self.db.commit()
                self.db.refresh(config)
                return config
            raise ValueError("Audio config not found for update")
        encrypted = self._encrypt_credentials(credentials)
        config = UserAudioConfig(
            user_id=user_id,
            provider_id=provider_id,
            display_name=display_name or AUDIO_PROVIDERS.get(provider_id, {}).get("display_name", provider_id),
            credentials_encrypted=encrypted,
            voice_id=voice_id,
            voice_settings=voice_settings or {},
            is_active=True,
        )
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return config

    def get_user_audio_configs(self, user_id: str) -> List[Dict[str, Any]]:
        """Retorna todas as configurações de áudio do usuário (ativas)."""
        configs = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .order_by(UserAudioConfig.created_at.desc())
            .all()
        )
        result = []
        for c in configs:
            settings = c.custom_settings or {}
            is_enabled = settings.get("_enabled", True)
            is_primary = settings.get("_primary", False)
            result.append({
                "id": str(c.id),
                "provider_id": c.provider_id,
                "display_name": c.display_name or AUDIO_PROVIDERS.get(c.provider_id, {}).get("display_name", c.provider_id),
                "voice_id": c.voice_id,
                "voice_settings": c.voice_settings or {},
                "custom_settings": {k: v for k, v in settings.items() if not k.startswith("_")},
                "last_used_at": c.last_used_at,
                "created_at": c.created_at,
                "is_enabled": is_enabled,
                "is_primary": is_primary,
            })
        return result

    def get_user_audio_credentials(self, user_id: str, config_id: str) -> tuple[str, dict, dict]:
        """
        Retorna (provider_id, credentials, settings) descriptografados para uma config.
        settings = voice_id + voice_settings para passar ao provider.
        """
        config = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.id == config_id,
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .first()
        )
        if not config:
            raise ValueError("Audio config not found")
        credentials = self._decrypt_credentials(config.credentials_encrypted)
        settings = {"voice_id": config.voice_id, **(config.voice_settings or {})}
        return config.provider_id, credentials, settings

    def get_primary_config_id(self, user_id: str) -> Optional[str]:
        """Retorna o id da config marcada como primária, ou a primeira ativa/enabled."""
        configs = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .all()
        )
        for c in configs:
            if (c.custom_settings or {}).get("_primary"):
                return str(c.id)
        for c in configs:
            if (c.custom_settings or {}).get("_enabled", True):
                return str(c.id)
        return None

    def delete_user_audio_config(self, user_id: str, config_id: str) -> bool:
        """Remove configuração (soft delete: is_active=False)."""
        config = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.id == config_id,
                UserAudioConfig.user_id == user_id,
            )
            .first()
        )
        if config:
            config.is_active = False
            self.db.commit()
            return True
        return False

    def toggle_user_audio_config(self, user_id: str, config_id: str) -> Dict[str, Any]:
        """Ativa/desativa config sem excluir."""
        config = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.id == config_id,
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .first()
        )
        if not config:
            raise ValueError("Config not found")
        settings = dict(config.custom_settings or {})
        current = settings.get("_enabled", True)
        settings["_enabled"] = not current
        config.custom_settings = settings
        self.db.commit()
        self.db.refresh(config)
        return {"id": config_id, "is_enabled": settings["_enabled"]}

    def set_primary_user_audio_config(self, user_id: str, config_id: str) -> Dict[str, Any]:
        """Define config como primária."""
        all_configs = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .all()
        )
        target = None
        for c in all_configs:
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
        return {"id": config_id, "is_primary": True}

    def mark_last_used(self, user_id: str, config_id: str) -> None:
        """Atualiza last_used_at da config."""
        from datetime import datetime, timezone

        config = (
            self.db.query(UserAudioConfig)
            .filter(
                UserAudioConfig.id == config_id,
                UserAudioConfig.user_id == user_id,
                UserAudioConfig.is_active == True,
            )
            .first()
        )
        if config:
            config.last_used_at = datetime.now(timezone.utc)
            self.db.commit()
