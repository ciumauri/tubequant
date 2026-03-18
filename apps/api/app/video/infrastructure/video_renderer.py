from __future__ import annotations

import asyncio
import os
from abc import ABC, abstractmethod
from io import BytesIO
from typing import Any, Callable, Iterable, List, Optional

import httpx

from app.services.generated_image_storage import get_generated_image_content
from app.video.domain import Group
from app.video.infrastructure.ffmpeg_subtitles import apply_subtitles_ffmpeg, safe_cleanup_srt
from app.video.infrastructure.moviepy_video_builder import (
    build_videos_from_groups,
    build_videos_from_groups_synced_audio,
)


ProgressCallback = Optional[Callable[[int], None]]


class VideoRenderer(ABC):
    @abstractmethod
    def render(
        self,
        groups: Iterable[Group],
        tmpdir: str,
        *,
        user_id: str,
        audio_path: Optional[str] = None,
        subtitles_path: Optional[str] = None,
        progress_callback: ProgressCallback = None,
    ) -> List[str]:
        """
        Renderiza um ou mais vídeos MP4 a partir dos grupos de cenas.

        - `audio_path=None`: usa durações declaradas no JSON (engine padrão).
        - `audio_path!=None`: usa engine sincronizada com áudio, onde a narração é o mestre.
        - `subtitles_path`: caminho para arquivo .srt opcional a ser queimado no MP4 final.
        """


class FFmpegCPURenderer(VideoRenderer):
    """
    Implementação atual baseada em MoviePy + FFmpeg (CPU only).

    - Usa libx264 com preset ultrafast e threads automáticos.
    - Pode aplicar legendas via filtro subtitles (arquivo .srt).
    """

    async def _image_fetcher(
        self,
        _client: httpx.AsyncClient,
        src: str,
        user_id: str,
    ) -> BytesIO:
        raw = (src or "").strip()
        if raw.startswith("/api/llm/generated-image/"):
            image_id = raw.split("/api/llm/generated-image/")[-1].split("?")[0].strip("/")
            result = get_generated_image_content(image_id, user_id)
            if not result:
                raise RuntimeError(f"Imagem não encontrada no storage: {image_id}")
            content, _media_type = result
            return BytesIO(content)
        if raw.startswith("http://") or raw.startswith("https://"):
            async with httpx.AsyncClient() as client:
                resp = await client.get(raw, timeout=30)
                resp.raise_for_status()
                return BytesIO(resp.content)
        result = get_generated_image_content(raw, user_id)
        if result:
            content, _media_type = result
            return BytesIO(content)
        raise RuntimeError(f"Src de imagem inválido ou inacessível: {src}")

    def _render_base_videos(
        self,
        groups: Iterable[Group],
        output_dir: str,
        *,
        user_id: str,
        audio_path: Optional[str],
        progress_callback: ProgressCallback,
    ) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        async def _go() -> List[str]:
            def _fetcher(client: httpx.AsyncClient, src: str) -> Any:
                return self._image_fetcher(client, src, user_id)

            if audio_path:
                return await build_videos_from_groups_synced_audio(
                    groups,
                    output_dir=output_dir,
                    audio_path=audio_path,
                    output_file_base="tubequant_video",
                    fps=25,
                    crossfade=False,
                    image_fetcher=_fetcher,
                    progress_callback=progress_callback,
                )
            return await build_videos_from_groups(
                groups,
                output_dir=output_dir,
                output_file_base="tubequant_video",
                image_fetcher=_fetcher,
                progress_callback=progress_callback,
            )

        return asyncio.run(_go())

    def render(
        self,
        groups: Iterable[Group],
        tmpdir: str,
        *,
        user_id: str,
        audio_path: Optional[str] = None,
        subtitles_path: Optional[str] = None,
        progress_callback: ProgressCallback = None,
    ) -> List[str]:
        output_dir = os.path.join(tmpdir, "rendered")
        base_paths = self._render_base_videos(
            groups,
            output_dir=output_dir,
            user_id=user_id,
            audio_path=audio_path,
            progress_callback=progress_callback,
        )

        # Se não houver legendas configuradas, retornamos os paths base.
        if not subtitles_path or not os.path.isfile(subtitles_path):
            return base_paths

        # CONCATENA TODOS OS VÍDEOS PRIMEIRO
        if len(base_paths) > 1:
            import subprocess
            import tempfile
            
            # Cria lista de vídeos para concatenar
            concat_list_path = os.path.join(tmpdir, "concat_list.txt")
            with open(concat_list_path, "w") as f:
                for path in base_paths:
                    f.write(f"file '{path}'\n")
            
            # Concatena todos os vídeos em um só
            final_video_path = os.path.join(tmpdir, "final_video.mp4")
            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_list_path,
                "-c", "copy",
                final_video_path
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Aplica legendas SÓ no vídeo final concatenado
            final_with_subtitles = apply_subtitles_ffmpeg(
                final_video_path,
                subtitles_path=subtitles_path,
                codec="libx264",
                preset="ultrafast",
                threads="auto",
            )
            
            return [final_with_subtitles]
        else:
            # Se só tem um vídeo, aplica legendas nele
            final_path = apply_subtitles_ffmpeg(
                base_paths[0],
                subtitles_path=subtitles_path,
                codec="libx264",
                preset="ultrafast",
                threads="auto",
            )
            return [final_path]


class FFmpegGPURenderer(VideoRenderer):
    """
    Casca para futura implementação com GPU (ex.: h264_nvenc).
    Mantém o mesmo contrato de VideoRenderer para permitir troca por variável de ambiente.
    """

    def render(
        self,
        groups: Iterable[Group],
        tmpdir: str,
        *,
        user_id: str,
        audio_path: Optional[str] = None,
        subtitles_path: Optional[str] = None,
        progress_callback: ProgressCallback = None,
    ) -> List[str]:
        raise NotImplementedError(
            "FFmpegGPURenderer ainda não está implementado. "
            "Configure RENDER_ENGINE=CPU enquanto o worker roda sem GPU."
        )


def get_video_renderer() -> VideoRenderer:
    """
    Factory simples baseada em variável de ambiente.

    RENDER_ENGINE=CPU (default) → FFmpegCPURenderer
    RENDER_ENGINE=GPU           → FFmpegGPURenderer
    """
    engine = (os.getenv("RENDER_ENGINE") or "CPU").strip().upper()
    if engine == "GPU":
        return FFmpegGPURenderer()
    return FFmpegCPURenderer()

