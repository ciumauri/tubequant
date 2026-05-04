"""
Use case: gera narração (TTS) a partir do texto usando o provider escolhido pelo usuário.
Orquestra providers (ElevenLabs, AWS Polly, Noiz.ai, Kokoro local) com BYOK quando aplicável.
Texto longo é dividido por sentenças (TextSplitterService) para evitar timeout e manter entonação.
"""
import logging
import os
import subprocess
import tempfile
import uuid
from typing import Any, Dict, List

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.application.services import TextSplitterService
from app.audio.utils import ensure_audio_output_dir

logger = logging.getLogger(__name__)

# Diretório padrão para áudios gerados
DEFAULT_AUDIO_STORAGE = "storage/audio"

# Limite por chunk (sentenças completas) — evita timeout e limite da API
MAX_CHARS_PER_CHUNK = 1500


def _get_ffmpeg_exe() -> str:
    """Retorna o path do ffmpeg: usa imageio-ffmpeg (bundled) ou 'ffmpeg' do sistema."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _concat_mp3_files(paths: List[str], output_path: str) -> None:
    """Concatena vários MP3 em um só usando ffmpeg (concat demuxer ou filter concat)."""
    import shutil
    if len(paths) == 1:
        shutil.copy(paths[0], output_path)
        return
    for p in paths:
        if not os.path.isfile(p):
            raise AudioProviderError(
                f"Arquivo de parte não encontrado: {p}",
                provider="noiz_ai",
            )
    ffmpeg_exe = _get_ffmpeg_exe()

    last_stderr: List[str] = []

    def _run_concat_demuxer() -> bool:
        """Concat demuxer (-f concat). Retorna True se gerou arquivo válido."""
        def _escape_path(path: str) -> str:
            p = os.path.abspath(path).replace("\\", "/")
            return p.replace("'", "'\\''")
        list_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        try:
            for p in paths:
                list_file.write(f"file '{_escape_path(p)}'\n")
            list_file.close()
            result = subprocess.run(
                [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", list_file.name, "-c", "copy", output_path],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.stderr:
                last_stderr.append((result.stderr or "")[-800:])
            return result.returncode == 0 and os.path.isfile(output_path) and os.path.getsize(output_path) > 0
        finally:
            try:
                os.unlink(list_file.name)
            except OSError:
                pass

    def _run_concat_filter() -> bool:
        """Filter concat (compatível quando demuxer falha)."""
        n = len(paths)
        inputs = []
        for p in paths:
            inputs.extend(["-i", p])
        # [0:a][1:a]...[n-1:a]concat=n=N:v=0:a=1[out]
        filter_parts = "".join(f"[{i}:a]" for i in range(n))
        filter_complex = f"{filter_parts}concat=n={n}:v=0:a=1[out]"
        result = subprocess.run(
            [ffmpeg_exe, "-y"] + inputs + ["-filter_complex", filter_complex, "-map", "[out]", output_path],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode == 0 and os.path.isfile(output_path) and os.path.getsize(output_path) > 0

    try:
        if _run_concat_demuxer():
            return
        logger.warning("Concat demuxer falhou ou arquivo vazio, tentando filter concat")
        if _run_concat_filter():
            return
        err_detail = last_stderr[-1] if last_stderr else "sem stderr"
        raise AudioProviderError(
            f"Falha ao concatenar áudios (ffmpeg): {err_detail}",
            provider="noiz_ai",
        )
    except FileNotFoundError:
        raise AudioProviderError(
            "ffmpeg não encontrado. Instale o pacote imageio-ffmpeg (pip) ou ffmpeg no sistema.",
            provider="noiz_ai",
        )
    except subprocess.TimeoutExpired:
        raise AudioProviderError("Timeout ao concatenar áudios.", provider="noiz_ai")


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
            provider_name: Nome do provedor (elevenlabs, aws_polly, noiz_ai).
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

        text = (text or "").strip()
        if not text:
            raise ValueError("O texto para narração não pode estar vazio.")

        filename = f"narration_{uuid.uuid4().hex}.mp3"
        if project_id:
            subdir = f"project_{project_id}"
            output_path = os.path.join(self.storage_dir, subdir, filename)
        else:
            output_path = os.path.join(self.storage_dir, filename)

        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        chunks = TextSplitterService.split_by_sentences(text, max_chars=MAX_CHARS_PER_CHUNK)
        logger.info("Narração: %d chunk(s) (total %d chars)", len(chunks), len(text))

        try:
            if len(chunks) == 1:
                return provider.generate_audio(text, credentials, settings, output_path)
            # Vários chunks: gera cada um e concatena
            temp_paths: List[str] = []
            for i, chunk in enumerate(chunks):
                part_path = output_path.replace(".mp3", f"_part{i}.mp3")
                provider.generate_audio(chunk, credentials, settings, part_path)
                temp_paths.append(part_path)
            _concat_mp3_files(temp_paths, output_path)
            for p in temp_paths:
                try:
                    os.unlink(p)
                except OSError:
                    pass
            return os.path.abspath(output_path)
        except AudioProviderError:
            raise
        except Exception as e:
            logger.exception("Erro no Use Case de Áudio (%s)", provider_name)
            raise AudioProviderError(
                f"Erro ao gerar narração ({provider_name}): {e}",
                provider=provider_name,
            ) from e

    def execute_single_chunk(
        self,
        provider_name: str,
        text: str,
        credentials: Dict[str, str],
        settings: Dict[str, Any],
        output_path: str,
    ) -> str:
        """
        Gera áudio para um único trecho (sem divisão em chunks).
        Usado pelo pipeline assíncrono para gerar cada parte e reportar progresso.
        """
        provider = self.providers.get((provider_name or "").lower())
        if not provider:
            raise ValueError(
                f"Provedor de áudio '{provider_name}' não suportado. "
                f"Disponíveis: {', '.join(self.providers.keys())}"
            )
        text = (text or "").strip()
        if not text:
            raise ValueError("O texto para narração não pode estar vazio.")
        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        return provider.generate_audio(text, credentials, settings, output_path)
