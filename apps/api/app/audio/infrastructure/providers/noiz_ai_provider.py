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
from app.audio.utils import ensure_audio_output_dir, get_noiz_proxy

logger = logging.getLogger(__name__)

NOIZ_BASE_URL = "https://noiz.ai/v1"
# Docs: https://docs.noiz.ai/api-documentation/text-to-speech
NOIZ_TTS_PATH = "/text-to-speech"


DEFAULT_VOICE_ID = "883b6b7c"  # The Mentor (Alex) — inglês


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

        voice_id = (settings.get("voice_id") or "").strip()
        speed = float(settings.get("speed", 1.0))

        if not voice_id:
            voice_id = DEFAULT_VOICE_ID

        proxy = get_noiz_proxy()
        timeout = httpx.Timeout(120.0, connect=30.0)
        url = f"{NOIZ_BASE_URL}{NOIZ_TTS_PATH}"
        files = {
            "text": (None, text),
            "voice_id": (None, voice_id),
            "speed": (None, str(speed)),
            "output_format": (None, "mp3"),
        }
        headers = {"Authorization": api_key}

        resp = None
        for try_proxy in ([proxy] if proxy else [None]) + ([None] if proxy else []):
            try:
                with httpx.Client(timeout=timeout, proxy=try_proxy, trust_env=True) as client:
                    resp = client.post(url, files=files, headers=headers)
                break
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                if try_proxy:
                    logger.warning("Noiz.ai timeout com proxy, tentando sem proxy")
                else:
                    raise AudioProviderError(
                        f"Falha ao conectar na API Noiz.ai: {e}",
                        provider="noiz_ai",
                    ) from e
            except httpx.HTTPError as e:
                raise AudioProviderError(
                    f"Falha ao conectar na API Noiz.ai: {e}",
                    provider="noiz_ai",
                ) from e

        if resp is None:
            raise AudioProviderError("Falha ao conectar na API Noiz.ai.", provider="noiz_ai")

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

        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        with open(output_path, "wb") as f:
            f.write(resp.content)

        return os.path.abspath(output_path)
