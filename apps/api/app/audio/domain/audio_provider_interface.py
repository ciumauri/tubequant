"""
Interface de contrato para provedores de áudio (TTS).
Todo novo provider deve herdar de IAudioProvider e implementar generate_audio.
"""
from abc import ABC, abstractmethod


class AudioProviderError(Exception):
    """Erro na geração de áudio pelo provider."""

    def __init__(self, message: str, provider: str = "", status_code: int | None = None):
        self.message = message
        self.provider = provider
        self.status_code = status_code
        super().__init__(message)


class IAudioProvider(ABC):
    """
    Contrato que todos os provedores de áudio devem implementar.
    O Use Case recebe credenciais brutas e repassa ao provider (único ponto de I/O).
    """

    @abstractmethod
    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio a partir do texto.

        Args:
            text: Texto a ser narrado.
            credentials: API keys e segredos (api_key, access_key, secret_key, etc.).
            settings: Configurações de voz (voice_id, stability, speed, etc.).
            output_path: Caminho absoluto onde salvar o arquivo .mp3/.wav.

        Returns:
            str: Caminho absoluto do arquivo gerado.

        Raises:
            AudioProviderError: Em caso de falha na API (429, 401, etc.).
        """
        pass
