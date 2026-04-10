"""
Provider ElevenLabs para TTS.
API: https://api.elevenlabs.io/v1/text-to-speech/{voice_id}
Docs: https://elevenlabs.io/docs/api-reference/text-to-speech/convert
"""
import logging
import os

import httpx

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.utils import ensure_audio_output_dir, get_http_proxy

logger = logging.getLogger(__name__)

ELEVENLABS_BASE_URL = "https://api.elevenlabs.io"
DEFAULT_VOICE_ID = "pNInz6obpg8ndEao7m8p"  # Adam
DEFAULT_MODEL = "eleven_multilingual_v2"


class ElevenLabsProvider(IAudioProvider):
    """Geração de áudio via ElevenLabs API."""

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio via ElevenLabs.
        Credenciais: api_key
        Settings: voice_id, model_id, stability, similarity_boost, speed
        """
        api_key = (credentials.get("api_key") or "").strip()
        if not api_key:
            raise AudioProviderError("API key do ElevenLabs não configurada.", provider="elevenlabs")

        voice_id = settings.get("voice_id") or DEFAULT_VOICE_ID
        model_id = settings.get("model_id") or DEFAULT_MODEL
        voice_settings = {
            "stability": float(settings.get("stability", 0.5)),
            "similarity_boost": float(settings.get("similarity_boost", 0.75)),
            "speed": float(settings.get("speed", 1.0)),
        }

        url = f"{ELEVENLABS_BASE_URL}/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": text,
            "model_id": model_id,
            "voice_settings": voice_settings,
        }

        proxy = get_http_proxy()
        try:
            with httpx.Client(timeout=60.0, proxy=proxy, trust_env=True) as client:
                resp = client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as e:
            logger.exception("ElevenLabs HTTP error")
            raise AudioProviderError(
                f"Falha ao conectar na API ElevenLabs: {e}",
                provider="elevenlabs",
            ) from e

        if resp.status_code != 200:
            detail = resp.text[:500] if resp.text else "Erro desconhecido"
            if resp.status_code == 429:
                detail = (
                    "Limite de cota atingido (10k chars/mês no plano free). "
                    "Tente MeloTTS em Configurações → Áudio (100% gratuito) ou aguarde o próximo mês."
                )
            elif resp.status_code == 422:
                detail = (
                    "Cota de caracteres esgotada ou parâmetros inválidos. "
                    "Use MeloTTS (gratuito) em Configurações → Áudio ou aguarde renovação da cota."
                )
            elif resp.status_code == 401:
                detail = "API key inválida ou expirada. Verifique em Configurações → Áudio (TTS) e cadastre uma chave válida do ElevenLabs."
            elif resp.status_code == 404:
                detail = "Voz não encontrada. A ElevenLabs pode ter alterado os IDs. Em Configurações → Áudio, edite a config e escolha outra voz (Adam, Antoni, Rachel, Bella)."
            raise AudioProviderError(
                f"ElevenLabs retornou {resp.status_code}: {detail}",
                provider="elevenlabs",
                status_code=resp.status_code,
            )

        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        with open(output_path, "wb") as f:
            f.write(resp.content)

        return os.path.abspath(output_path)
