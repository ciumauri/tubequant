"""
Provider Kokoro (Kokoro-82M) — TTS open-weight local, adequado a CPU.
Biblioteca: https://github.com/hexgrad/kokoro · Pesos Apache-2.0.

Responsabilidades deste módulo:
- Carregar KPipeline por idioma + dispositivo (cache em memória no processo).
- Sintetizar áudio via Kokoro e gravar MP3 (transcodificação ffmpeg a partir de WAV 24 kHz).
Não contém regras de negócio de utilizador; credenciais/settings vêm do BYOK.
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import threading
from typing import Any, Optional

import numpy as np

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.utils import ensure_audio_output_dir

logger = logging.getLogger(__name__)

SAMPLE_RATE = 24000

_pipeline_cache: dict[str, Any] = {}
_pipeline_lock = threading.Lock()

DEFAULT_LANG = "p"
DEFAULT_VOICE_PT_BR = "pf_dora"


def _get_ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _audio_to_mp3(
    audio_float: np.ndarray,
    sample_rate: int,
    output_path: str,
) -> None:
    """Converte amostras float (mono) em MP3 via WAV intermédio."""
    try:
        import soundfile as sf
    except ImportError as e:
        raise AudioProviderError(
            "soundfile não instalado (necessário para Kokoro). pip install soundfile",
            provider="kokoro",
        ) from e

    audio_float = np.asarray(audio_float, dtype=np.float32).reshape(-1)
    if audio_float.size == 0:
        raise AudioProviderError("Kokoro devolveu áudio vazio.", provider="kokoro")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        sf.write(wav_path, audio_float, sample_rate, subtype="PCM_16")
        ffmpeg = _get_ffmpeg_exe()
        result = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                wav_path,
                "-codec:a",
                "libmp3lame",
                "-qscale:a",
                "2",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if result.returncode != 0 or not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
            err = (result.stderr or result.stdout or "")[:800]
            raise RuntimeError(f"ffmpeg: {err}")
    finally:
        try:
            os.unlink(wav_path)
        except OSError:
            pass


def _get_pipeline(lang_code: str, device: Optional[str]):
    """
    Uma KPipeline por (lang_code, device) — o modelo descarrega do Hugging Face
    no primeiro uso (pode demorar e requer rede).
    """
    from kokoro import KPipeline

    key = f"{lang_code}|{device or 'auto'}"
    with _pipeline_lock:
        if key not in _pipeline_cache:
            try:
                _pipeline_cache[key] = KPipeline(lang_code=lang_code, device=device)
            except Exception as e:
                logger.exception("Kokoro KPipeline init failed")
                msg = str(e)
                if "en_core_web_sm" in msg or "Can't find model" in msg:
                    msg += (
                        " — Para inglês (lang a/b), instale o modelo spaCy: "
                        "`pip install spacy && python -m spacy download en_core_web_sm` "
                        "(na imagem Docker isto já deve estar incluído)."
                    )
                raise AudioProviderError(
                    f"Falha ao iniciar Kokoro (idioma={lang_code}, device={device}): {msg}",
                    provider="kokoro",
                ) from e
        return _pipeline_cache[key]


def _result_audio_to_numpy(res: Any) -> np.ndarray:
    """Extrai array numpy mono a partir de KPipeline.Result."""
    import torch

    a = res.audio
    if a is None:
        return np.array([], dtype=np.float32)
    if isinstance(a, torch.Tensor):
        return a.detach().float().cpu().numpy().reshape(-1)
    return np.asarray(a, dtype=np.float32).reshape(-1)


class KokoroProvider(IAudioProvider):
    """
    TTS local Kokoro-82M. Sem API key: opcionalmente `device` nas credenciais
    (cpu | cuda | mps | vazio = auto, que pode preferir GPU se existir).
    """

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        try:
            import kokoro  # noqa: F401
        except ImportError as e:
            raise AudioProviderError(
                "Pacote kokoro não instalado. Instale: pip install kokoro>=0.9.4 soundfile "
                "e, em Linux, espeak-ng (ex.: apt install espeak-ng).",
                provider="kokoro",
            ) from e

        text = (text or "").strip()
        if not text:
            raise AudioProviderError("Texto vazio.", provider="kokoro")

        raw_lang = (settings.get("lang_code") or settings.get("language") or DEFAULT_LANG).strip()
        lang_code = (raw_lang[:1] or DEFAULT_LANG).lower()

        voice = (settings.get("voice_id") or settings.get("voice") or DEFAULT_VOICE_PT_BR).strip()
        if not voice:
            raise AudioProviderError("Defina o nome da voz Kokoro (voice_id), ex.: pf_dora ou af_heart.", provider="kokoro")

        try:
            speed = float(settings.get("speed", 1.0))
        except (TypeError, ValueError):
            speed = 1.0

        dev_raw = (credentials.get("device") or "").strip().lower()
        if dev_raw in ("", "auto", "default"):
            device: Optional[str] = "cpu"
        else:
            device = dev_raw

        pipeline = _get_pipeline(lang_code, device)

        parts: list[np.ndarray] = []
        try:
            for res in pipeline(text, voice=voice, speed=speed, split_pattern=r"\n+"):
                chunk = _result_audio_to_numpy(res)
                if chunk.size:
                    parts.append(chunk)
        except Exception as e:
            logger.exception("Kokoro synthesis failed")
            raise AudioProviderError(
                f"Erro na síntese Kokoro: {e}",
                provider="kokoro",
            ) from e

        if not parts:
            raise AudioProviderError("Kokoro não gerou áudio. Verifique voz e idioma (lang_code).", provider="kokoro")

        combined = np.concatenate(parts) if len(parts) > 1 else parts[0]
        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        try:
            _audio_to_mp3(combined, SAMPLE_RATE, output_path)
        except AudioProviderError:
            raise
        except Exception as e:
            raise AudioProviderError(f"Falha ao gravar MP3: {e}", provider="kokoro") from e

        return os.path.abspath(output_path)
