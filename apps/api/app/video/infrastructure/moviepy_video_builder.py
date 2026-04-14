"""Motor de renderização de vídeo baseado em MoviePy.

Responsável por:
- Baixar imagens a partir de URLs
- Aplicar zoom progressivo suave
- Posicionar elementos no frame
- Concatenar cenas e grupos
- Escrever vídeos MP4 (libx264) e retornar paths gerados

Performance: convém que os assets no R2 já estejam exactamente na resolução do grupo (largura
e altura iguais ao tuple usado no render, ver RESOLUTION_MAP — ex. 1920×1080 em full-hd, ou
1080×1920 se o vosso pipeline usar vertical com as mesmas chaves). Quando coincidem, o pipeline
omite o resize inicial no MoviePy; imagens maiores forçam reamostragem até aos efeitos zoom/pan,
o que aumenta muito o custo de CPU no write_videofile.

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
from PIL import Image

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
BASE_RENDER_FPS = int(os.getenv("VIDEO_BASE_RENDER_FPS", "24") or "24")
ENABLE_DUST_OVERLAY = (os.getenv("VIDEO_ENABLE_DUST_OVERLAY", "0").strip().lower() in {"1", "true", "yes"})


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


def _write_videofile_ffmpeg_threads() -> int:
    """0 = auto FFmpeg; 1–32 = limite explícito (reduz pico de RAM no encode, útil no worker Celery)."""
    raw = (os.getenv("VIDEO_WRITE_FFMPEG_THREADS") or "").strip()
    if not raw or raw.lower() in ("auto", "0"):
        return 0
    try:
        n = int(raw)
        return max(1, min(32, n))
    except ValueError:
        return 0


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
        # threads=0 = auto; ver ``VIDEO_WRITE_FFMPEG_THREADS`` (ex.: 2 em VPS com pouca RAM)
        "threads": _write_videofile_ffmpeg_threads(),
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


def _image_pixel_size(path: str) -> tuple[int, int] | None:
    """Lê (largura, altura) do ficheiro sem carregar pixels inteiros quando possível."""
    try:
        with Image.open(path) as im:
            return int(im.size[0]), int(im.size[1])
    except Exception:
        return None


def _image_clip_at_output_size(
    image_path: str,
    duration_f: float,
    resolution: tuple[int, int],
) -> ImageClip:
    """
    ImageClip ancorado na resolução de saída. Se a imagem já tiver esse tamanho em pixels,
    não chama resize(resolution) — evita reamostragem desnecessária em cada frame até aos efeitos.
    """
    w_out, h_out = resolution
    clip = ImageClip(image_path).set_duration(duration_f)
    sz = _image_pixel_size(image_path)
    if sz is not None and sz[0] == w_out and sz[1] == h_out:
        return clip
    return clip.resize(resolution)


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

    base_clip = _image_clip_at_output_size(image_path, duration_f, resolution)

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
    # Overlay reduzido para manter custo de CPU baixo em vídeos longos.
    dust_w = max(160, int(w_out // 5))
    dust_h = max(90, int(h_out // 5))

    rng = np.random.default_rng(seed)

    # Base de noise + specks pré-calculada (sem loop por partícula em runtime).
    grain = rng.random((dust_h, dust_w), dtype=np.float32)
    specks = rng.random((dust_h, dust_w), dtype=np.float32)
    leak_band = rng.random((1, dust_w), dtype=np.float32)

    # Mapa RGB base: poeira clara e vazamentos suaves.
    base_rgb = np.zeros((dust_h, dust_w, 3), dtype=np.float32)
    dust_mask = grain > 0.82
    spark_mask = specks > 0.992
    base_rgb[dust_mask] += np.array([0.20, 0.18, 0.15], dtype=np.float32)
    base_rgb[spark_mask] += np.array([0.55, 0.45, 0.35], dtype=np.float32)
    leak = (leak_band * 0.10).astype(np.float32)
    base_rgb[:, :, 0] += leak
    base_rgb[:, :, 1] += leak * 0.75
    base_rgb[:, :, 2] += leak * 0.55

    def make_frame(t: float) -> np.ndarray:
        t0 = float(t % overlay_loop_duration)

        # Movimento translacional simples (barato): só roll em eixos.
        shift_x = int((t0 * 7.0) % dust_w)
        shift_y = int((t0 * 5.0) % dust_h)
        frame = np.roll(base_rgb, shift=(shift_y, shift_x), axis=(0, 1))

        # Twinkle suave (evita frame idêntico sem custo alto).
        twinkle = 0.78 + 0.22 * (0.5 + 0.5 * np.sin((2.0 * np.pi * t0) / max(0.1, overlay_loop_duration)))
        frame = frame * twinkle * float(intensity)
        frame = np.clip(frame, 0, 1.0)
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
    fps: int = BASE_RENDER_FPS,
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
            group_video_temps: list[str] = []

            for scene_idx, scene in enumerate(group.scenes, start=1):
                scene_clips: list[object] = []

                for element_idx, element in enumerate(scene.elements, start=1):
                    if element.type == "image":
                        try:
                            image_bytes = await fetcher(client, element.src)
                        except Exception as exc:  # noqa: BLE001
                            logger.error("Erro ao baixar imagem %s: %s", element.src, exc)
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
                            try:
                                os.remove(temp_path)
                            except OSError:
                                logger.warning("Não foi possível remover arquivo temp %s", temp_path)

                    elif element.type == "video":
                        try:
                            video_bytes = await fetcher(client, element.src)
                        except Exception as exc:  # noqa: BLE001
                            logger.error("Erro ao baixar vídeo %s: %s", element.src, exc)
                            raise
                        vhash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                        with tempfile.NamedTemporaryFile(
                            suffix=f"_{vhash}.mp4",
                            delete=False,
                            dir=None,
                        ) as tmp_file:
                            tmp_file.write(video_bytes.getvalue())
                            temp_path = tmp_file.name
                        group_video_temps.append(temp_path)
                        try:
                            from app.video.infrastructure.moviepy_stock_broll import (  # noqa: PLC0415
                                _scene_clip_from_stock_file,
                            )

                            vid_clip = _scene_clip_from_stock_file(
                                temp_path, float(element.duration), resolution
                            )
                            scene_clips.append(vid_clip)
                        except Exception as exc:  # noqa: BLE001
                            logger.error("Erro ao processar vídeo %s: %s", element.src, exc)
                            raise
                    else:
                        logger.warning("Elemento de tipo não suportado: %s", element.type)

                if scene_clips:
                    final_scene = concatenate_videoclips(scene_clips, method="compose")
                    all_scene_clips.append(final_scene)

            if all_scene_clips:
                final_video = concatenate_videoclips(all_scene_clips, method="compose")
                if ENABLE_DUST_OVERLAY:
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
            for p in group_video_temps:
                try:
                    os.remove(p)
                except OSError:
                    pass

    return output_files


CROSSFADE_DURATION = 0.5


async def build_videos_from_groups_synced_audio(
    groups: Iterable[Group],
    output_dir: str,
    audio_path: str,
    output_file_base: str = "output_video",
    fps: int = BASE_RENDER_FPS,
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
                group_sync_video_temps: list[str] = []

                for scene_idx, scene in enumerate(group.scenes, start=1):
                    if start_sec >= audio.duration:
                        break

                    for element_idx, element in enumerate(scene.elements, start=1):
                        if element.type not in ("image", "video"):
                            continue

                        end_sec = start_sec + float(element.duration)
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

                        if element.type == "image":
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
                        else:
                            try:
                                video_bytes = await fetcher(client, element.src)
                            except Exception as exc:  # noqa: BLE001
                                logger.error("Erro ao baixar vídeo %s: %s", element.src, exc)
                                segment.close()
                                raise

                            vhash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                            with tempfile.NamedTemporaryFile(
                                suffix=f"_{vhash}.mp4",
                                delete=False,
                                dir=None,
                            ) as tmp_file:
                                tmp_file.write(video_bytes.getvalue())
                                temp_path = tmp_file.name
                            group_sync_video_temps.append(temp_path)
                            try:
                                from app.video.infrastructure.moviepy_stock_broll import (  # noqa: PLC0415
                                    _scene_clip_from_stock_synced,
                                )

                                clip = _scene_clip_from_stock_synced(
                                    temp_path, segment, resolution
                                )
                                scene_clips_list.append(clip)
                            except Exception as exc:  # noqa: BLE001
                                logger.error("Erro ao processar vídeo %s: %s", element.src, exc)
                                segment.close()
                                raise

                        start_sec = end_sec

                global_start_sec = start_sec

                if not scene_clips_list:
                    for p in group_sync_video_temps:
                        try:
                            os.remove(p)
                        except OSError:
                            pass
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

                if ENABLE_DUST_OVERLAY:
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
                for p in group_sync_video_temps:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
    finally:
        try:
            audio.close()
        except Exception:
            pass

    return output_files

