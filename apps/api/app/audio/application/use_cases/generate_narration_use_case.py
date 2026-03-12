"""
Use case: gera narração (TTS) a partir do texto usando o provider escolhido pelo usuário.
Orquestra providers (ElevenLabs, AWS Polly, Noiz.ai, MeloTTS) com BYOK.
"""
import logging
import os
import uuid
from typing import Any, Dict

from app.audio.domain import IAudioProvider, AudioProviderError

logger = logging.getLogger(__name__)

# Diretório padrão para áudios gerados
DEFAULT_AUDIO_STORAGE = "storage/audio"


class GenerateNarrationUseCase:
    """
    Orquestra a geração de narração usando diferentes provedores de áudio (BYOK).
    Segue o padrão de Clean Architecture e Use Cases.
    """

    def __init__(
        self,
        providers: Dict[str, IAudioProvider] | None = None,
        storage_dir: str | None = None,
    ):
        """
        Injeção de dependência dos provedores disponíveis.

        Args:
            providers: Dicionário provider_name -> IAudioProvider. Se None, usa get_audio_providers().
            storage_dir: Diretório para salvar áudios. Default: storage/audio
        """
        if providers is None:
            from app.audio.infrastructure.providers import get_audio_providers
            providers = get_audio_providers()
        self.providers = providers
        self.storage_dir = (storage_dir or DEFAULT_AUDIO_STORAGE).strip()

    def execute(
        self,
        provider_name: str,
        text: str,
        credentials: Dict[str, str],
        settings: Dict[str, Any],
        project_id: str | None = None,
    ) -> str:
        """
        Executa a geração de áudio.

        Args:
            provider_name: Nome do provedor (elevenlabs, aws_polly, noiz_ai, melo_tts).
            text: O roteiro a ser narrado.
            credentials: API keys e segredos do usuário.
            settings: Configurações de voz (voice_id, stability, etc.).
            project_id: ID do projeto para organizar no storage (opcional).

        Returns:
            str: Caminho absoluto do arquivo .mp3 gerado.

        Raises:
            ValueError: Provider inválido ou texto vazio.
            AudioProviderError: Erro na API do provider.
        """
        provider = self.providers.get((provider_name or "").lower())
        if not provider:
            raise ValueError(
                f"Provedor de áudio '{provider_name}' não suportado. "
                f"Disponíveis: {', '.join(self.providers.keys())}"
            )

        if not (text or "").strip():
            raise ValueError("O texto para narração não pode estar vazio.")

        filename = f"narration_{uuid.uuid4().hex}.mp3"
        if project_id:
            subdir = f"project_{project_id}"
            output_path = os.path.join(self.storage_dir, subdir, filename)
        else:
            output_path = os.path.join(self.storage_dir, filename)

        try:
            return provider.generate_audio(text, credentials, settings, output_path)
        except AudioProviderError:
            raise
        except Exception as e:
            logger.exception("Erro no Use Case de Áudio (%s)", provider_name)
            raise AudioProviderError(
                f"Erro ao gerar narração ({provider_name}): {e}",
                provider=provider_name,
            ) from e
