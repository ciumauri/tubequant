"""
Provider Noiz.ai para TTS.
API: https://noiz.ai/v1
Docs: https://docs.noiz.ai/api-documentation
Auth: Authorization header com API Key
"""
import logging
import os
from typing import Any

import httpx

from app.audio.domain import IAudioProvider, AudioProviderError

logger = logging.getLogger(__name__)

NOIZ_BASE_URL = "https://noiz.ai/v1"
# Endpoint de TTS conforme documentação (pode variar - verificar docs.noiz.ai)
NOIZ_TTS_PATH = "/tts/generate"


class NoizAIProvider(IAudioProvider):
    """Geração de áudio via Noiz.ai API."""

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio via Noiz.ai.
        Credenciais: api_key
        Settings: voice_id, speed
        """
        api_key = (credentials.get("api_key") or "").strip()
        if not api_key:
            raise AudioProviderError("API key do Noiz.ai não configurada.", provider="noiz_ai")

        voice_id = settings.get("voice_id") or "default"
        speed = float(settings.get("speed", 1.0))

        url = f"{NOIZ_BASE_URL}{NOIZ_TTS_PATH}"
        headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "text": text,
            "voice_id": voice_id,
            "speed": speed,
        }

        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as e:
            logger.exception("Noiz.ai HTTP error")
            raise AudioProviderError(
                f"Falha ao conectar na API Noiz.ai: {e}",
                provider="noiz_ai",
            ) from e

        if resp.status_code != 200:
            detail = resp.text[:500] if resp.text else "Erro desconhecido"
            if resp.status_code == 401:
                detail = "API key inválida ou expirada."
            elif resp.status_code == 429:
                detail = "Limite de cota atingido. Tente novamente mais tarde."
            raise AudioProviderError(
                f"Noiz.ai retornou {resp.status_code}: {detail}",
                provider="noiz_ai",
                status_code=resp.status_code,
            )

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(resp.content)

        return os.path.abspath(output_path)
