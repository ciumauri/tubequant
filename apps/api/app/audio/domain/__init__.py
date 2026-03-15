"""Domain do módulo de áudio."""
from app.audio.domain.audio_provider_interface import IAudioProvider, AudioProviderError

__all__ = ["IAudioProvider", "AudioProviderError"]
