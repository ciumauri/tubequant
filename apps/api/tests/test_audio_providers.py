"""
Testes dos providers de áudio (com mocks de HTTP/boto3).
"""
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from app.audio.domain import AudioProviderError
from app.audio.infrastructure.providers.elevenlabs_provider import ElevenLabsProvider
from app.audio.infrastructure.providers.aws_polly_provider import AWSPollyProvider
from app.audio.infrastructure.providers.aws_polly_ssml import plain_text_to_ssml
from app.audio.infrastructure.providers.noiz_ai_provider import NoizAIProvider


class TestElevenLabsProvider:
    """Testes do ElevenLabsProvider."""

    @patch("app.audio.infrastructure.providers.elevenlabs_provider.httpx.Client")
    def test_generate_audio_success(self, mock_client_cls):
        """Gera áudio com sucesso e salva no path."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b"fake-mp3-content"
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_client.__enter__.return_value = mock_client
        mock_client.__exit__.return_value = None
        mock_client_cls.return_value = mock_client

        provider = ElevenLabsProvider()
        with tempfile.TemporaryDirectory() as tmp:
            output_path = str(Path(tmp) / "narration.mp3")
            result = provider.generate_audio(
                text="Hello",
                credentials={"api_key": "sk-test"},
                settings={"voice_id": "adam"},
                output_path=output_path,
            )
            assert result == str(Path(output_path).resolve())
            assert Path(output_path).exists()
            assert Path(output_path).read_bytes() == b"fake-mp3-content"

    def test_generate_audio_raises_without_api_key(self):
        """Levanta AudioProviderError sem API key."""
        provider = ElevenLabsProvider()
        with pytest.raises(AudioProviderError, match="API key"):
            provider.generate_audio("Hello", {}, {}, "/tmp/out.mp3")

    @patch("httpx.Client")
    def test_generate_audio_raises_on_401(self, mock_client_cls):
        """Levanta AudioProviderError em 401."""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "Unauthorized"
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_client.__enter__.return_value = mock_client
        mock_client_cls.return_value = mock_client

        provider = ElevenLabsProvider()
        with pytest.raises(AudioProviderError, match="401"):
            provider.generate_audio(
                "Hello",
                credentials={"api_key": "sk-invalid"},
                settings={},
                output_path="/tmp/out.mp3",
            )


class TestAWSPollySSML:
    """SSML Polly: pausas e ritmo."""

    def test_plain_text_to_ssml_breaks_and_prosody(self):
        ssml = plain_text_to_ssml(
            "Olá. Segunda frase! E terceira?",
            {},
        )
        assert ssml.startswith("<speak>")
        assert "</speak>" in ssml
        assert '<break time="450ms"/>' in ssml
        assert "prosody" in ssml
        assert "98%" in ssml

    def test_plain_text_escapes_xml(self):
        ssml = plain_text_to_ssml("Tom & Jerry.", {})
        assert "&amp;" in ssml
        assert "<speak>" in ssml


class TestAWSPollyProvider:
    """Testes do AWSPollyProvider."""

    @patch("boto3.client")
    def test_generate_audio_uses_ssml_by_default(self, mock_client_cls):
        mock_polly = MagicMock()
        mock_stream = MagicMock()
        mock_stream.read.return_value = b"fake"
        mock_polly.synthesize_speech.return_value = {"AudioStream": mock_stream}
        mock_client_cls.return_value = mock_polly

        provider = AWSPollyProvider()
        with tempfile.TemporaryDirectory() as tmp:
            output_path = str(Path(tmp) / "n.mp3")
            provider.generate_audio(
                "Frase um. Frase dois.",
                credentials={"access_key": "a", "secret_key": "s"},
                settings={"voice_id": "Camila"},
                output_path=output_path,
            )
            assert Path(output_path).read_bytes() == b"fake"
            kw = mock_polly.synthesize_speech.call_args.kwargs
            assert kw.get("TextType") == "ssml"
            assert "<break" in kw.get("Text", "")

    def test_generate_audio_raises_without_credentials(self):
        """Levanta AudioProviderError sem access_key ou secret_key."""
        provider = AWSPollyProvider()
        with pytest.raises(AudioProviderError, match="obrigatórios"):
            provider.generate_audio("Hello", {}, {}, "/tmp/out.mp3")

        with pytest.raises(AudioProviderError, match="obrigatórios"):
            provider.generate_audio(
                "Hello",
                credentials={"access_key": "x"},
                settings={},
                output_path="/tmp/out.mp3",
            )


class TestNoizAIProvider:
    """Testes do NoizAIProvider."""

    def test_generate_audio_raises_without_api_key(self):
        """Levanta AudioProviderError sem API key."""
        provider = NoizAIProvider()
        with pytest.raises(AudioProviderError, match="API key"):
            provider.generate_audio("Hello", {}, {}, "/tmp/out.mp3")
