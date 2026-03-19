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
import random
import tempfile
from io import BytesIO
from collections.abc import Awaitable, Callable
from typing import Iterable, List, Optional

import httpx
import numpy as np

# Proglog (dependency of MoviePy): progress logger para atualizar VideoGenerationTask no DB
try:
    from proglog import ProgressBarLogger
except ImportError:
    ProgressBarLogger = None  # type: ignore[misc, assignment]

# Igual video_editing_api: MoviePy 1.0.3 + Pillow 9.5 (evita ANTIALIAS removido no Pillow 10)
# crossfadein/crossfadeout estão em compositing.transitions (transfx), não em vfx
from moviepy.editor import (  # type: ignore
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    AudioFileClip,
    VideoClip,
    concatenate_videoclips,
    vfx,
)
from moviepy.video.compositing.transitions import crossfadein, crossfadeout

from app.video.domain import Group

logger = logging.getLogger(__name__)

# Threads no ffmpeg para vídeos longos (reduz pico de RAM)
WRITE_VIDEO_THREADS = 4

DEFAULT_FPS = 30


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
    fps: int = DEFAULT_FPS,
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


def _make_zoom_range(clip: ImageClip, start_zoom: float, end_zoom: float, duration: float) -> ImageClip:
    """Aplica zoom linear (start_zoom -> end_zoom) com resize do MoviePy."""

    def zoom(t: float) -> float:
        if duration <= 0:
            return float(start_zoom)
        progress = max(0.0, min(1.0, t / duration))
        return float(start_zoom) + (float(end_zoom) - float(start_zoom)) * progress

    return clip.resize(zoom)


def _parse_anchor(position: object, *, axis: int) -> str:
    """
    Extrai um anchor simples ("left"/"center"/"right" e "top"/"center"/"bottom")
    a partir de position retornado por _validate_position().
    """
    if isinstance(position, str):
        if position in {"left", "right", "center", "top", "bottom"}:
            return position
        return "center"
    try:
        v = position[axis]  # type: ignore[index]
        if v in {"left", "right", "center", "top", "bottom"}:
            return v
    except Exception:
        pass
    return "center"


def _choose_scene_effect(seed: int) -> str:
    options = ("zoom_in", "zoom_out", "pan_left_to_right")
    rng = random.Random(seed)
    return rng.choice(options)


def _make_effect_clip(
    *,
    image_path: str,
    duration: float,
    resolution: tuple[int, int],
    position: str | tuple | object,
    zoom_factor: float,
    effect_type: str,
    seed: int,
):  # -> CompositeVideoClip
    """
    Cria um clip final "ancorado" na resolucao (resolution), aplicando zoom/pan.
    Retorna CompositeVideoClip para garantir crop/posicao consistentes no output.
    """
    if duration <= 0:
        duration = 0.1

    w_out, h_out = resolution
    duration_f = float(duration)

    zoom_factor = float(zoom_factor or 1.0)
    zoom_min = 1.05
    zoom_max = max(zoom_min, zoom_factor)

    base_clip = ImageClip(image_path).set_duration(duration_f).resize(resolution)

    if effect_type == "zoom_in":
        zoom_clip = _make_zoom_range(base_clip, start_zoom=1.0, end_zoom=zoom_max, duration=duration_f)
        return CompositeVideoClip([zoom_clip.set_position(position)], size=resolution).set_duration(duration_f)

    if effect_type == "zoom_out":
        zoom_clip = _make_zoom_range(base_clip, start_zoom=zoom_max, end_zoom=1.0, duration=duration_f)
        return CompositeVideoClip([zoom_clip.set_position(position)], size=resolution).set_duration(duration_f)

    # pan_left_to_right
    pan_clip = base_clip.resize(zoom_max)
    w_clip, h_clip = pan_clip.size

    # Determina o anchor vertical a partir da posicao declarativa.
    # Horizontal vira sempre pan left->right.
    if isinstance(position, tuple):
        y_anchor = _parse_anchor(position, axis=1)
    else:
        y_anchor = _parse_anchor(position, axis=0)

    if y_anchor == "top":
        y0 = 0.0
    elif y_anchor == "bottom":
        y0 = float(h_out - h_clip)
    else:
        y0 = float((h_out - h_clip) / 2)

    x_start = 0.0
    x_end = float(w_out - w_clip)

    def pan_pos(t: float) -> tuple[float, float]:
        if duration_f <= 0:
            return (x_start, y0)
        progress = max(0.0, min(1.0, t / duration_f))
        x = x_start + (x_end - x_start) * progress
        return (float(x), float(y0))

    anchored = CompositeVideoClip([pan_clip.set_position(pan_pos)], size=resolution)
    return anchored.set_duration(duration_f)


def _make_dust_overlay_clip(
    *,
    duration: float,
    resolution: tuple[int, int],
    seed: int,
    overlay_loop_duration: float = 5.0,
    intensity: float = 0.12,
):
    """
    Overlay procedural de "dust particles" para gerar pixels em movimento.
    Funciona mesmo sem arquivos externos e faz loop por overlay_loop_duration.
    """
    duration_f = float(duration)
    if duration_f <= 0:
        duration_f = 0.1

    w_out, h_out = resolution
    dust_w = max(240, int(w_out // 3))
    dust_h = max(135, int(h_out // 3))

    # Trajetorias periodicas no loop.
    rng = np.random.default_rng(seed)
    num_particles = int(max(35, min(90, (w_out * h_out) / (1280 * 720) * 60)))
    particles = []
    for _ in range(num_particles):
        x0 = float(rng.random())
        y0 = float(rng.random())
        vx = float((rng.random() - 0.5) * 0.22)
        vy = float((rng.random() - 0.5) * 0.18)
        size = float(0.6 + rng.random() * 2.0)
        brightness = float(0.35 + rng.random() * 0.65)
        particles.append((x0, y0, vx, vy, size, brightness))

    # Usa grids 2D coerentes (dust_h x dust_w) para que cortes locais tenham shapes compatíveis.
    x_grid, y_grid = np.meshgrid(
        np.arange(dust_w, dtype=np.float32),
        np.arange(dust_h, dtype=np.float32),
    )

    def make_frame(t: float) -> np.ndarray:
        t0 = float(t % overlay_loop_duration)
        rng_t = np.random.default_rng(seed + int(t0 * 1000))

        noise = rng_t.random((dust_h, dust_w), dtype=np.float32)
        dust_mask = noise > 0.995

        frame = np.zeros((dust_h, dust_w, 3), dtype=np.float32)

        # Blobs difusos (varia pixels com suavidade).
        for leak_i in range(2):
            x_center = ((t0 * (0.04 + leak_i * 0.015) + 0.15 + leak_i * 0.37) % 1.0) * dust_w
            sigma = 22.0 + leak_i * 18.0
            g = np.exp(-((x_grid - x_center) ** 2) / (2.0 * sigma**2)).astype(np.float32)
            frame[:, :, 0] += g * (0.03 + 0.02 * leak_i)
            frame[:, :, 1] += g * (0.02 + 0.02 * leak_i)
            frame[:, :, 2] += g * (0.015 + 0.02 * leak_i)

        for x0, y0, vx, vy, size, brightness in particles:
            x = (x0 + vx * t0) % 1.0
            y = (y0 + vy * t0) % 1.0
            px = x * dust_w
            py = y * dust_h
            r = max(1.0, size)

            x1 = int(max(0, px - 3 * r))
            x2 = int(min(dust_w, px + 3 * r))
            y1 = int(max(0, py - 3 * r))
            y2 = int(min(dust_h, py + 3 * r))
            if x2 <= x1 or y2 <= y1:
                continue

            xs = x_grid[y1:y2, x1:x2]
            ys = y_grid[y1:y2, x1:x2]
            dist2 = (xs - px) ** 2 + (ys - py) ** 2
            blob = np.exp(-dist2 / (2.0 * (r**2)))

            frame[y1:y2, x1:x2, :] += blob[:, :, None] * brightness

        frame[dust_mask] += 1.2
        frame *= float(intensity)
        frame = np.clip(frame, 0, 1)
        return (frame * 255.0).astype(np.uint8)

    dust = VideoClip(make_frame, duration=duration_f)
    return dust.resize((w_out, h_out))


def _create_synced_scene(
    image_path: str,
    audio_segment: AudioFileClip,
    position: str | tuple,
    zoom_factor: float,
    resolution: tuple[int, int],
    effect_type: str,
    seed: int,
) -> VideoFileClip:
    """
    Áudio é o mestre: duração do clipe = duração exata do segmento de áudio.
    Zoom/pan com efeito aleatorio, mantendo output "ancorado" na resolution.
    """
    duration = float(audio_segment.duration)
    if duration <= 0:
        duration = 0.1
    pos = _validate_position(position) if isinstance(position, str) else position
    clip = _make_effect_clip(
        image_path=image_path,
        duration=duration,
        resolution=resolution,
        position=pos,
        zoom_factor=zoom_factor,
        effect_type=effect_type,
        seed=seed,
    )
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
    fps: int = DEFAULT_FPS,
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

            for scene_idx, scene in enumerate(group.scenes, start=1):
                scene_clips: list[object] = []

                for element_idx, element in enumerate(scene.elements, start=1):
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
                        zoom_factor = float(element.zoom or 1.0)
                        duration = float(element.duration)

                        seed = int(
                            hashlib.md5(
                                f"{group_idx}|{scene_idx}|{element_idx}|{element.src}".encode("utf-8")
                            ).hexdigest(),
                            16,
                        )
                        effect_type = _choose_scene_effect(seed)

                        image_clip = _make_effect_clip(
                            image_path=temp_path,
                            duration=duration,
                            resolution=resolution,
                            position=position,
                            zoom_factor=zoom_factor,
                            effect_type=effect_type,
                            seed=seed,
                        )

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
                dust = _make_dust_overlay_clip(
                    duration=float(getattr(final_video, "duration", 0.0) or 0.0),
                    resolution=resolution,
                    seed=group_idx * 1337 + 7,
                    overlay_loop_duration=5.0,
                    intensity=0.12,
                )
                final_video = CompositeVideoClip([final_video, dust], size=resolution)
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
    fps: int = DEFAULT_FPS,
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

                for scene_idx, scene in enumerate(group.scenes, start=1):
                    if start_sec >= audio.duration:
                        break

                    for element_idx, element in enumerate(scene.elements, start=1):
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
                            seed = int(
                                hashlib.md5(
                                    f"{group_idx}|{scene_idx}|{element_idx}|{element.src}".encode("utf-8")
                                ).hexdigest(),
                                16,
                            )
                            effect_type = _choose_scene_effect(seed)
                            clip = _create_synced_scene(
                                temp_path,
                                segment,
                                position,
                                element.zoom,
                                resolution,
                                effect_type=effect_type,
                                seed=seed,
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

                dust = _make_dust_overlay_clip(
                    duration=float(getattr(final_video, "duration", 0.0) or 0.0),
                    resolution=resolution,
                    seed=group_idx * 1337 + 7,
                    overlay_loop_duration=5.0,
                    intensity=0.12,
                )
                final_video = CompositeVideoClip([final_video, dust], size=resolution)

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

