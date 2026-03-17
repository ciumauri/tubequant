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
from typing import Iterable, List

import httpx

# MoviePy: compat entre versões.
# - v1 costuma expor `moviepy.editor`
# - v2 removeu `moviepy.editor` e reorganizou exports
try:  # MoviePy v1
    from moviepy.editor import ImageClip, VideoFileClip, concatenate_videoclips  # type: ignore
except ModuleNotFoundError:  # MoviePy v2
    from moviepy.video.VideoClip import ImageClip  # type: ignore
    from moviepy.video.io.VideoFileClip import VideoFileClip  # type: ignore
    from moviepy import concatenate_videoclips  # type: ignore

from app.video.domain import Group

logger = logging.getLogger(__name__)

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
                # MoviePy escreve o vídeo usando ffmpeg (libx264)
                final_video.write_videofile(output_path, fps=fps, codec="libx264")
                output_files.append(os.path.abspath(output_path))

    return output_files

