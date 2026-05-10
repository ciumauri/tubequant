"""
Use case: gera narração (TTS) a partir do texto usando o provider escolhido pelo usuário.
Orquestra providers (ElevenLabs, AWS Polly, Noiz.ai, Kokoro local) com BYOK quando aplicável.
Texto longo é dividido por sentenças (TextSplitterService) para evitar timeout e manter entonação.

Modo segmentado: cortes injetados externamente (ex.: beats PicoClaw); paralelismo com ThreadPoolExecutor
+ limite de workers; retry exponencial por segmento; duração real via ffprobe.
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.application.services import TextSplitterService
from app.audio.utils import ensure_audio_output_dir

logger = logging.getLogger(__name__)

# Diretório padrão para áudios gerados
DEFAULT_AUDIO_STORAGE = "storage/audio"

# Limite por chunk (sentenças completas) — evita timeout e limite da API
MAX_CHARS_PER_CHUNK = 1500

# Modo segmentado: pools de threads (providers síncronos) + retry por segmento
DEFAULT_MAX_PARALLEL_SEGMENTS = 5
DEFAULT_SEGMENT_MAX_ATTEMPTS = 3


def _get_ffprobe_exe() -> str:
    """Mesmo bundle que ffmpeg (imageio-ffmpeg) quando disponível."""
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        d = os.path.dirname(ffmpeg)
        name = "ffprobe.exe" if os.name == "nt" else "ffprobe"
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate):
            return candidate
    except Exception:
        pass
    return "ffprobe"


def ffprobe_duration_sec(path: str) -> float:
    """Duração em segundos via ffprobe (format=duration)."""
    if not os.path.isfile(path):
        raise AudioProviderError(f"Arquivo inexistente para ffprobe: {path}", provider="system")
    ffprobe = _get_ffprobe_exe()
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "")[:400]
        raise AudioProviderError(f"ffprobe falhou ({result.returncode}): {err}", provider="system")
    line = (result.stdout or "").strip().split("\n")[0].strip()
    return float(line)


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

    def execute_segmented(
        self,
        provider_name: str,
        segments: List[Dict[str, Any]],
        credentials: Dict[str, str],
        settings: Dict[str, Any],
        project_id: str | None = None,
        *,
        generate_master: bool = True,
        max_parallel: int = DEFAULT_MAX_PARALLEL_SEGMENTS,
        max_retries_per_segment: int = DEFAULT_SEGMENT_MAX_ATTEMPTS,
    ) -> Dict[str, Any]:
        """
        Gera um MP3 por segmento em paralelo (pool limitado), mede duração com ffprobe,
        opcionalmente concatena master. Falhas parciais não abortam a task inteira.

        Cada item de `segments`: {"index": int, "text": str, "timestamp": optional str}

        Retorno JSON-compatível:
            master_path: abs path ou None
            segments: [{index, path, duration_sec, status, timestamp_ref, error?}]
            errors: [{index, message}]
            partial_success: bool
            any_success: bool
        """
        provider = self.providers.get((provider_name or "").lower())
        if not provider:
            raise ValueError(
                f"Provedor de áudio '{provider_name}' não suportado. "
                f"Disponíveis: {', '.join(self.providers.keys())}"
            )
        if not segments:
            raise ValueError("Lista de segmentos vazia.")

        ordered = sorted(segments, key=lambda s: int(s.get("index", 0)))
        filename_prefix = f"narration_seg_{uuid.uuid4().hex}"
        if project_id:
            subdir = f"project_{project_id}"
            base_dir = os.path.join(self.storage_dir, subdir)
        else:
            base_dir = self.storage_dir
        ensure_audio_output_dir(base_dir)
        base_abs = os.path.abspath(base_dir)

        workers = max(1, min(int(max_parallel), len(ordered)))

        def synthesize_one(seg: Dict[str, Any]) -> Dict[str, Any]:
            idx = int(seg.get("index", -1))
            text = (seg.get("text") or "").strip()
            ts = seg.get("timestamp")
            ts_str = str(ts).strip() if ts is not None else None
            if not text:
                return {
                    "index": idx,
                    "path": None,
                    "duration_sec": None,
                    "status": "failed",
                    "timestamp_ref": ts_str,
                    "error": "texto vazio",
                }
            part_path = os.path.join(
                base_abs, f"{filename_prefix}_i{idx}_{uuid.uuid4().hex[:8]}.mp3"
            )
            delay = 0.5
            last_err: Optional[BaseException] = None
            for attempt in range(max_retries_per_segment):
                try:
                    provider.generate_audio(text, credentials, settings, part_path)
                    dur = ffprobe_duration_sec(part_path)
                    return {
                        "index": idx,
                        "path": os.path.abspath(part_path),
                        "duration_sec": round(dur, 3),
                        "status": "success",
                        "timestamp_ref": ts_str,
                        "error": None,
                    }
                except BaseException as e:
                    last_err = e
                    logger.warning(
                        "Segmento %s tentativa %s/%s falhou: %s",
                        idx,
                        attempt + 1,
                        max_retries_per_segment,
                        e,
                    )
                    try:
                        if os.path.isfile(part_path):
                            os.unlink(part_path)
                    except OSError:
                        pass
                    if attempt < max_retries_per_segment - 1:
                        time.sleep(delay)
                        delay = min(delay * 2.0, 8.0)
            msg = str(last_err)[:500] if last_err else "falha desconhecida"
            return {
                "index": idx,
                "path": None,
                "duration_sec": None,
                "status": "failed",
                "timestamp_ref": ts_str,
                "error": msg,
            }

        outcomes: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(synthesize_one, seg) for seg in ordered]
            for fut in as_completed(futures):
                outcomes.append(fut.result())

        outcomes.sort(key=lambda x: x["index"])
        errors_list = [
            {"index": o["index"], "message": o["error"]}
            for o in outcomes
            if o["status"] == "failed" and o.get("error")
        ]
        successes = [o for o in outcomes if o["status"] == "success" and o.get("path")]
        any_success = len(successes) > 0
        partial_success = any_success and len(errors_list) > 0

        master_path: Optional[str] = None
        if generate_master and successes:
            paths_ordered = [s["path"] for s in successes]
            master_fn = f"narration_master_{uuid.uuid4().hex}.mp3"
            master_path = os.path.join(base_abs, master_fn)
            _concat_mp3_files(paths_ordered, master_path)
            master_path = os.path.abspath(master_path)

        return {
            "master_path": master_path,
            "segments": outcomes,
            "errors": errors_list,
            "partial_success": partial_success,
            "any_success": any_success,
        }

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
