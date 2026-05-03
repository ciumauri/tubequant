"""
Provider AWS Polly para TTS.
Usa boto3 para synthesize_speech.
Docs: https://docs.aws.amazon.com/polly/
Vozes PT-BR: Camila, Vitória, Ricardo
"""
import logging
import os
from typing import Any

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.utils import ensure_audio_output_dir
from app.audio.infrastructure.providers.aws_polly_ssml import plain_text_to_ssml

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "Camila"
DEFAULT_ENGINE = "neural"
DEFAULT_REGION = "us-east-1"


class AWSPollyProvider(IAudioProvider):
    """Geração de áudio via AWS Polly."""

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio via AWS Polly.
        Credenciais: access_key, secret_key, region (opcional)
        Settings: voice_id (ex.: Camila, Vitória, Ricardo)
        """
        access_key = (credentials.get("access_key") or "").strip()
        secret_key = (credentials.get("secret_key") or "").strip()
        if not access_key or not secret_key:
            raise AudioProviderError(
                "Access key e secret key da AWS são obrigatórios.",
                provider="aws_polly",
            )

        voice_id = settings.get("voice_id") or DEFAULT_VOICE
        engine = settings.get("engine") or DEFAULT_ENGINE
        region = (credentials.get("region") or DEFAULT_REGION).strip()
        # SSML com pausas explícitas melhora muito o ritmo em PT-BR vs. texto plano (Polly).
        # Desative com voice_settings: { "use_ssml": false }
        use_ssml = settings.get("use_ssml", True)
        if isinstance(use_ssml, str):
            use_ssml = use_ssml.lower() in ("1", "true", "yes", "on")

        try:
            import boto3
            from botocore.exceptions import ClientError, BotoCoreError
        except ImportError:
            raise AudioProviderError(
                "boto3 não instalado. Execute: pip install boto3",
                provider="aws_polly",
            )

        try:
            polly = boto3.client(
                "polly",
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=region,
            )
            if use_ssml:
                speech_body = plain_text_to_ssml(text, settings)
                synth_kw: dict = {
                    "Text": speech_body,
                    "TextType": "ssml",
                    "OutputFormat": "mp3",
                    "VoiceId": voice_id,
                    "Engine": engine,
                }
            else:
                synth_kw = {
                    "Text": text,
                    "OutputFormat": "mp3",
                    "VoiceId": voice_id,
                    "Engine": engine,
                }
            response = polly.synthesize_speech(**synth_kw)
        except (ClientError, BotoCoreError) as e:
            logger.exception("AWS Polly error")
            msg = str(e)
            if "InvalidCredentials" in msg or "SignatureDoesNotMatch" in msg:
                msg = "Credenciais AWS inválidas."
            elif "Throttling" in msg or "RateExceeded" in msg:
                msg = "Limite de requisições atingido. Tente novamente mais tarde."
            raise AudioProviderError(
                f"AWS Polly: {msg}",
                provider="aws_polly",
            ) from e

        stream = response.get("AudioStream")
        if not stream:
            raise AudioProviderError("AWS Polly retornou resposta sem áudio.", provider="aws_polly")

        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        with open(output_path, "wb") as f:
            f.write(stream.read())

        return os.path.abspath(output_path)
