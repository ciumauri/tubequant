"""
Provider MeloTTS para TTS.
Suporta dois modos:
1. Local: biblioteca melo.api.TTS (requer pip install MeloTTS)
2. API REST: MeloTTS_Server_Api ou similar (api_url nas credenciais)
Docs: https://github.com/myshell-ai/MeloTTS
"""
import logging
import os
from typing import Any

import httpx

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.utils import ensure_audio_output_dir, get_http_proxy

logger = logging.getLogger(__name__)

DEFAULT_LANGUAGE = "BR"
DEFAULT_SPEAKER = "EN-BR"


class MeloTTSProvider(IAudioProvider):
    """Geração de áudio via MeloTTS (local ou API REST)."""

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio via MeloTTS.
        Credenciais: api_url (opcional - se vazio usa lib local)
        Settings: language (BR, EN, ES, etc.), speaker_id
        """
        api_url = (credentials.get("api_url") or "").strip() or None

        if api_url:
            return self._generate_via_api(text, api_url, settings, output_path)
        return self._generate_via_lib(text, settings, output_path)

    def _generate_via_api(
        self,
        text: str,
        api_url: str,
        settings: dict,
        output_path: str,
    ) -> str:
        """Gera via API REST (MeloTTS_Server_Api)."""
        url = f"{api_url.rstrip('/')}/tts/generate"
        payload = {
            "text": text,
            "language": settings.get("language", DEFAULT_LANGUAGE),
            "speaker_id": settings.get("speaker_id", DEFAULT_SPEAKER),
            "speed": float(settings.get("speed", 1.0)),
        }

        proxy = get_http_proxy()
        try:
            with httpx.Client(timeout=120.0, proxy=proxy, trust_env=True) as client:
                resp = client.post(url, json=payload)
        except httpx.HTTPError as e:
            logger.exception("MeloTTS API error")
            raise AudioProviderError(
                f"Falha ao conectar no MeloTTS ({api_url}): {e}",
                provider="melo_tts",
            ) from e

        if resp.status_code != 200:
            detail = resp.text[:500] if resp.text else "Erro desconhecido"
            raise AudioProviderError(
                f"MeloTTS retornou {resp.status_code}: {detail}",
                provider="melo_tts",
                status_code=resp.status_code,
            )

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(resp.content)

        return os.path.abspath(output_path)

    def _generate_via_lib(
        self,
        text: str,
        settings: dict,
        output_path: str,
    ) -> str:
        """Gera via biblioteca MeloTTS local."""
        try:
            from melo.api import TTS
        except ImportError:
            raise AudioProviderError(
                "MeloTTS não instalado. Execute: pip install MeloTTS && python -m unidic download. "
                "Ou configure api_url para usar MeloTTS via API REST.",
                provider="melo_tts",
            )

        language = settings.get("language", DEFAULT_LANGUAGE)
        speaker_id = settings.get("speaker_id", DEFAULT_SPEAKER)
        speed = float(settings.get("speed", 1.0))

        try:
            model = TTS(language=language, device="auto")
            speaker_ids = model.hps.data.spk2id
            speaker = speaker_ids.get(speaker_id, list(speaker_ids.values())[0])
            ensure_audio_output_dir(os.path.dirname(output_path) or ".")
            model.tts_to_file(text, speaker, output_path, speed=speed)
            return os.path.abspath(output_path)
        except Exception as e:
            logger.exception("MeloTTS lib error")
            raise AudioProviderError(
                f"Erro no MeloTTS: {e}",
                provider="melo_tts",
            ) from e
