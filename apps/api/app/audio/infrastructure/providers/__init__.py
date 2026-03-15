"""Providers de áudio (TTS)."""
from typing import Dict

from app.audio.domain import IAudioProvider
from app.audio.infrastructure.providers.elevenlabs_provider import ElevenLabsProvider
from app.audio.infrastructure.providers.aws_polly_provider import AWSPollyProvider
from app.audio.infrastructure.providers.noiz_ai_provider import NoizAIProvider
from app.audio.infrastructure.providers.melo_tts_provider import MeloTTSProvider


def get_audio_providers() -> Dict[str, IAudioProvider]:
    """Retorna dicionário de provedores disponíveis."""
    return {
        "elevenlabs": ElevenLabsProvider(),
        "aws_polly": AWSPollyProvider(),
        "noiz_ai": NoizAIProvider(),
        "melo_tts": MeloTTSProvider(),
    }
