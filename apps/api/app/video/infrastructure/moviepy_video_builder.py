"""Motor de renderização de vídeo baseado em MoviePy.

Responsável por:
- Baixar imagens a partir de URLs
- Aplicar zoom progressivo suave
- Posicionar elementos no frame
- Concatenar cenas e grupos
- Escrever vídeos MP4 (libx264) e retornar paths gerados

Esta camada deve ser chamada pelos use cases, que não conhecem MoviePy diretamente.
"""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from io import BytesIO
from collections.abc import Awaitable, Callable
from typing import Iterable, List, Optional

import httpx

# Proglog (dependency of MoviePy): progress logger para atualizar VideoGenerationTask no DB
try:
    from proglog import ProgressBarLogger
except ImportError:
    ProgressBarLogger = None  # type: ignore[misc, assignment]

# Igual video_editing_api: MoviePy 1.0.3 + Pillow 9.5 (evita ANTIALIAS removido no Pillow 10)
# crossfadein/crossfadeout estão em compositing.transitions (transfx), não em vfx
from moviepy.editor import (  # type: ignore
    ImageClip,
    VideoFileClip,
    AudioFileClip,
    concatenate_videoclips,
    vfx,
)
from moviepy.video.compositing.transitions import crossfadein, crossfadeout

from app.video.domain import Group

logger = logging.getLogger(__name__)

# Threads no ffmpeg para vídeos longos (reduz pico de RAM)
WRITE_VIDEO_THREADS = 4


def _make_progress_logger(
    progress_callback: Optional[Callable[[int], None]],
) -> Optional[object]:
    """Logger que chama progress_callback(0-100) durante write_videofile. Exige proglog."""
    if not progress_callback or ProgressBarLogger is None:
        return None

    class _DBProgressLogger(ProgressBarLogger):
        def bars_callback(self, bar: str, attr: str, value: object, old_value: object = None) -> None:
            try:
                total = self.bars.get(bar, {}).get("total") or 1
                pct = int((float(value) / float(total)) * 100) if total else 0
                progress_callback(min(100, max(0, pct)))
            except Exception:
                pass

    return _DBProgressLogger()


def _write_videofile(
    clip: object,
    output_path: str,
    fps: int = 25,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> None:
    """Escreve MP4 com libx264, preset ultrafast, threads automáticos e yuv420p (compatibilidade)."""
    kwargs = {
        "fps": fps,
        "codec": "libx264",
        # threads=0 = auto (deixa o FFmpeg escolher baseado em CPUs disponíveis)
        "threads": 0,
        # preset ultrafast reduz uso de CPU por quadro à custa de compressão menos eficiente,
        # ideal para nosso worker sem GPU em vídeos longos (10min+).
        "ffmpeg_params": ["-preset", "ultrafast", "-pix_fmt", "yuv420p"],
    }
    logger_obj = _make_progress_logger(progress_callback)
    if logger_obj is not None:
        kwargs["logger"] = logger_obj
    clip.write_videofile(output_path, **kwargs)

RESOLUTION_MAP = {
    "full-hd": (1920, 1080),
    "hd": (1280, 720),
    "sd": (640, 480),
}


def _validate_position(position: str) -> tuple[str, str] | str:
    """Mapeia a posição declarativa para o formato aceito pelo MoviePy."""
    position_map = {
        "center-center": "center",
        "top-left": ("left", "top"),
        "top-right": ("right", "top"),
        "bottom-left": ("left", "bottom"),
        "bottom-right": ("right", "bottom"),
        "center-top": ("center", "top"),
        "center-bottom": ("center", "bottom"),
    }
    return position_map.get(position, "center")


def _make_zoom(clip: ImageClip, zoom_factor: float, duration: float) -> ImageClip:
    """Aplica zoom progressivo suave (1.0 → zoom_factor) ao longo da duração.

    Implementado via resize com função em função do tempo (t).
    """

    if zoom_factor <= 1.0:
        return clip

    def zoom(t: float) -> float:
        # Zoom linear suave ao longo de toda a duração
        if duration <= 0:
            return 1.0
        progress = max(0.0, min(1.0, t / duration))
        return 1.0 + (zoom_factor - 1.0) * progress

    return clip.resize(zoom)


def _create_synced_scene(
    image_path: str,
    audio_segment: AudioFileClip,
    position: str | tuple,
    zoom_factor: float,
    resolution: tuple[int, int],
) -> VideoFileClip:
    """
    Áudio é o mestre: duração do clipe = duração exata do segmento de áudio.
    Zoom Ken Burns adaptativo: 1.0 → zoom_factor ao longo da duração real (curta = zoom mais rápido, longa = suave).
    """
    duration = float(audio_segment.duration)
    if duration <= 0:
        duration = 0.1
    clip = (
        ImageClip(image_path)
        .set_duration(duration)
        .resize(resolution)
        .set_position(_validate_position(position) if isinstance(position, str) else position)
    )
    clip = _make_zoom(clip, zoom_factor, duration)
    clip = clip.set_audio(audio_segment)
    return clip


async def _download_image(client: httpx.AsyncClient, url: str) -> BytesIO:
    """Baixa a imagem e devolve como BytesIO."""
    resp = await client.get(url, timeout=30)
    resp.raise_for_status()
    return BytesIO(resp.content)


async def build_videos_from_groups(
    groups: Iterable[Group],
    output_dir: str,
    output_file_base: str = "output_video",
    fps: int = 25,
    image_fetcher: Callable[[httpx.AsyncClient, str], Awaitable[BytesIO]] | None = None,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> List[str]:
    """Gera vídeos a partir da lista de grupos validada pelo domínio.

    - Um MP4 por grupo (mantendo a mesma semântica do video_editing_api).
    - Retorna lista de paths absolutos dos arquivos gerados.
    """

    os.makedirs(output_dir, exist_ok=True)

    output_files: List[str] = []

    fetcher = image_fetcher or _download_image

    async with httpx.AsyncClient() as client:
        for group_idx, group in enumerate(groups, start=1):
            resolution = RESOLUTION_MAP.get(group.resolution, (1920, 1080))
            all_scene_clips: list[VideoFileClip] = []

            for scene in group.scenes:
                scene_clips: list[ImageClip] = []

                for element in scene.elements:
                    # Hoje só temos image, mas já deixamos preparado para futuros tipos.
                    if element.type != "image":
                        logger.warning("Elemento de tipo não suportado: %s", element.type)
                        continue

                    try:
                        image_bytes = await fetcher(client, element.src)
                    except Exception as exc:  # noqa: BLE001
                        logger.error("Erro ao baixar imagem %s: %s", element.src, exc)
                        raise

                    # Nome temporário determinístico por URL
                    image_hash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                    with tempfile.NamedTemporaryFile(
                        suffix=f"_{image_hash}.png",
                        delete=False,
                        dir=None,
                    ) as tmp_file:
                        tmp_file.write(image_bytes.getvalue())
                        temp_path = tmp_file.name

                    try:
                        position = _validate_position(element.position)
                        zoom_factor = element.zoom
                        duration = float(element.duration)

                        image_clip = (
                            ImageClip(temp_path)
                            .set_duration(duration)
                            .resize(resolution)
                            .set_position(position)
                        )

                        image_clip = _make_zoom(image_clip, zoom_factor, duration)

                        scene_clips.append(image_clip)
                    except Exception as exc:  # noqa: BLE001
                        logger.error("Erro ao processar imagem %s: %s", element.src, exc)
                        raise
                    finally:
                        # Remover arquivo temporário
                        try:
                            os.remove(temp_path)
                        except OSError:
                            logger.warning("Não foi possível remover arquivo temp %s", temp_path)

                if scene_clips:
                    final_scene = concatenate_videoclips(scene_clips, method="compose")
                    all_scene_clips.append(final_scene)

            if all_scene_clips:
                final_video = concatenate_videoclips(all_scene_clips, method="compose")
                output_path = os.path.join(
                    output_dir,
                    f"{output_file_base}_{group_idx}.mp4",
                )
                _write_videofile(final_video, output_path, fps=fps, progress_callback=progress_callback)
                output_files.append(os.path.abspath(output_path))

    return output_files


CROSSFADE_DURATION = 0.5


async def build_videos_from_groups_synced_audio(
    groups: Iterable[Group],
    output_dir: str,
    audio_path: str,
    output_file_base: str = "output_video",
    fps: int = 25,
    crossfade: bool = False,
    image_fetcher: Callable[[httpx.AsyncClient, str], Awaitable[BytesIO]] | None = None,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> List[str]:
    """
    Áudio é o mestre: cada cena usa a duração exata do segmento de áudio correspondente.
    Zoom Ken Burns adaptativo à duração real.
    crossfade=False por padrão: transfx.crossfadein/out com mask em ImageClip causa listras horizontais.
    """
    os.makedirs(output_dir, exist_ok=True)
    output_files: List[str] = []
    fetcher = image_fetcher or _download_image

    audio = AudioFileClip(audio_path)
    try:
        async with httpx.AsyncClient() as client:
            # Tempo cumulativo no áudio (um único arquivo para todos os grupos)
            global_start_sec = 0.0
            for group_idx, group in enumerate(groups, start=1):
                resolution = RESOLUTION_MAP.get(group.resolution, (1920, 1080))
                start_sec = global_start_sec
                scene_clips_list: list[VideoFileClip] = []

                for scene in group.scenes:
                    if start_sec >= audio.duration:
                        break
                    for element in scene.elements:
                        if element.type != "image":
                            continue
                        end_sec = start_sec + float(element.duration)
                        # Segmento do áudio (mestre): duração real; nunca ultrapassa fim do áudio
                        seg_end = min(end_sec, audio.duration) if audio.duration else end_sec
                        if start_sec >= seg_end:
                            start_sec = end_sec
                            continue
                        segment = audio.subclip(start_sec, seg_end)
                        duration_actual = float(segment.duration)
                        if duration_actual <= 0:
                            segment.close()
                            start_sec = end_sec
                            continue

                        try:
                            image_bytes = await fetcher(client, element.src)
                        except Exception as exc:  # noqa: BLE001
                            logger.error("Erro ao baixar imagem %s: %s", element.src, exc)
                            segment.close()
                            raise

                        image_hash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                        with tempfile.NamedTemporaryFile(
                            suffix=f"_{image_hash}.png",
                            delete=False,
                            dir=None,
                        ) as tmp_file:
                            tmp_file.write(image_bytes.getvalue())
                            temp_path = tmp_file.name

                        try:
                            position = _validate_position(element.position)
                            clip = _create_synced_scene(
                                temp_path,
                                segment,
                                position,
                                element.zoom,
                                resolution,
                            )
                            scene_clips_list.append(clip)
                        except Exception as exc:  # noqa: BLE001
                            logger.error("Erro ao processar cena %s: %s", element.src, exc)
                            segment.close()
                            raise
                        finally:
                            try:
                                os.remove(temp_path)
                            except OSError:
                                pass

                        start_sec = end_sec

                global_start_sec = start_sec

                if not scene_clips_list:
                    continue

                if crossfade and len(scene_clips_list) > 1:
                    # Crossfade: último 0.5s de cada clipe fade out, primeiro 0.5s fade in (transfx, não vfx)
                    d = CROSSFADE_DURATION
                    faded = []
                    for c in scene_clips_list:
                        c = c.fx(crossfadeout, d).fx(crossfadein, d)
                        faded.append(c)
                    final_video = concatenate_videoclips(faded, padding=-d)
                else:
                    final_video = concatenate_videoclips(scene_clips_list, method="compose")

                output_path = os.path.join(
                    output_dir,
                    f"{output_file_base}_{group_idx}.mp4",
                )
                _write_videofile(final_video, output_path, fps=fps, progress_callback=progress_callback)
                output_files.append(os.path.abspath(output_path))
                for c in scene_clips_list:
                    try:
                        c.close()
                    except Exception:
                        pass
    finally:
        try:
            audio.close()
        except Exception:
            pass

    return output_files

