from __future__ import annotations

import asyncio
import os
import tempfile
from abc import ABC, abstractmethod
from io import BytesIO
from typing import Any, Callable, Iterable, List, Optional, TYPE_CHECKING

import httpx

from app.services.generated_image_storage import get_generated_image_content
from app.services.generated_video_storage import get_generated_video_content

if TYPE_CHECKING:
    from app.video.infrastructure.stock_broll_provider import StockBrollProvider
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
        stock_broll: bool = False,
        stock_broll_provider: Optional["StockBrollProvider"] = None,
        stock_broll_hybrid: bool = False,
    ) -> List[str]:
        """
        Renderiza um ou mais vídeos MP4 a partir dos grupos de cenas.

        - `audio_path=None`: usa durações declaradas no JSON (engine padrão).
        - `audio_path!=None`: usa engine sincronizada com áudio, onde a narração é o mestre.
        - `subtitles_path`: caminho para arquivo .srt opcional a ser queimado no MP4 final.
        - `stock_broll=True`: baixa clipes (Pexels/Pixabay) por cena em vez de imagens.
        - `stock_broll_hybrid=True` (com `stock_broll=True` e áudio): alterna por cena entre stock e imagem do JSON.
        - `stock_broll_provider`: opcional; se None com stock_broll, usa env via StockBrollProvider.from_env().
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
        if raw.startswith("/api/video/generated-video/"):
            video_id = raw.split("/api/video/generated-video/")[-1].split("?")[0].strip("/")
            result = get_generated_video_content(video_id, user_id)
            if not result:
                raise RuntimeError(f"Vídeo não encontrado no storage: {video_id}")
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
        stock_broll: bool = False,
        stock_broll_provider: Optional["StockBrollProvider"] = None,
        stock_broll_hybrid: bool = False,
    ) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        async def _go() -> List[str]:
            if stock_broll:
                from app.video.infrastructure.moviepy_stock_broll import (
                    build_videos_from_groups_stock,
                    build_videos_from_groups_stock_hybrid_synced_audio,
                    build_videos_from_groups_stock_synced_audio,
                )
                from app.video.infrastructure.stock_broll_provider import StockBrollProvider

                prov = stock_broll_provider or StockBrollProvider.from_env()
                use_hybrid = bool(stock_broll_hybrid) and bool(audio_path)
                if bool(stock_broll_hybrid) and not audio_path:
                    logger.warning(
                        "stock_broll_hybrid sem áudio: fallback para clipes stock em todas as cenas."
                    )
                if use_hybrid:
                    return await build_videos_from_groups_stock_hybrid_synced_audio(
                        groups,
                        output_dir=output_dir,
                        audio_path=audio_path,
                        provider=prov,
                        image_fetcher=lambda c, src: self._image_fetcher(c, src, user_id),
                        output_file_base="tubequant_video",
                        fps=24,
                        crossfade=False,
                        progress_callback=progress_callback,
                    )
                if audio_path:
                    return await build_videos_from_groups_stock_synced_audio(
                        groups,
                        output_dir=output_dir,
                        audio_path=audio_path,
                        provider=prov,
                        output_file_base="tubequant_video",
                        fps=24,
                        crossfade=False,
                        progress_callback=progress_callback,
                    )
                return await build_videos_from_groups_stock(
                    groups,
                    output_dir=output_dir,
                    provider=prov,
                    output_file_base="tubequant_video",
                    fps=24,
                    progress_callback=progress_callback,
                )

            def _fetcher(client: httpx.AsyncClient, src: str) -> Any:
                return self._image_fetcher(client, src, user_id)

            if audio_path:
                return await build_videos_from_groups_synced_audio(
                    groups,
                    output_dir=output_dir,
                    audio_path=audio_path,
                    output_file_base="tubequant_video",
                    fps=24,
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
        stock_broll: bool = False,
        stock_broll_provider: Optional["StockBrollProvider"] = None,
        stock_broll_hybrid: bool = False,
    ) -> List[str]:
        output_dir = os.path.join(tmpdir, "rendered")
        base_paths = self._render_base_videos(
            groups,
            output_dir=output_dir,
            user_id=user_id,
            audio_path=audio_path,
            progress_callback=progress_callback,
            stock_broll=stock_broll,
            stock_broll_provider=stock_broll_provider,
            stock_broll_hybrid=stock_broll_hybrid,
        )

        # Se não houver legendas configuradas, retornamos os paths base.
        if not subtitles_path or not os.path.isfile(subtitles_path):
            return base_paths

        # APLICA LEGENDAS DE FORMA SIMPLES - SEM COMPLICAÇÃO
        final_paths: List[str] = []
        try:
            for path in base_paths:
                final_path = apply_subtitles_ffmpeg(
                    path,
                    subtitles_path=subtitles_path,
                    codec="libx264",
                    preset="ultrafast",
                    threads="auto",
                )
                final_paths.append(final_path)
        finally:
            safe_cleanup_srt(subtitles_path, base_dir=tmpdir)
        
        return final_paths

    def _adjust_srt_timing_for_video(self, original_srt: str, adjusted_srt: str, offset: float, video_duration: float):
        """
        Ajusta o timing do SRT para um vídeo específico.
        Aplica offset e filtra legendas que pertencem a este vídeo.
        """
        import re
        
        with open(original_srt, 'r') as f:
            content = f.read()
        
        # Parse SRT blocks
        blocks = re.split(r'\n\s*\n', content.strip())
        adjusted_blocks = []
        subtitle_index = 1
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                # Extract timing
                timing_line = lines[1]
                match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', timing_line)
                
                if match:
                    start_time = self._srt_time_to_seconds(match.group(1))
                    end_time = self._srt_time_to_seconds(match.group(2))
                    
                    # Verifica se esta legenda pertence a este vídeo
                    if start_time >= offset and start_time < offset + video_duration:
                        # Ajusta timing para o vídeo local (remove offset)
                        adjusted_start = start_time - offset
                        adjusted_end = end_time - offset
                        
                        # Converte de volta para formato SRT
                        new_start = self._seconds_to_srt_time(adjusted_start)
                        new_end = self._seconds_to_srt_time(adjusted_end)
                        
                        # Cria bloco ajustado
                        adjusted_block = f"{subtitle_index}\n{new_start} --> {new_end}\n{lines[2]}"
                        adjusted_blocks.append(adjusted_block)
                        subtitle_index += 1
        
        # Write adjusted SRT
        with open(adjusted_srt, 'w') as f:
            f.write('\n\n'.join(adjusted_blocks))

    def _adjust_srt_timing(self, original_srt: str, adjusted_srt: str, video_durations: List[float]):
        """
        Ajusta o timing do SRT para o vídeo concatenado.
        Se o SRT original tem timing para múltiplos vídeos, ajusta para o vídeo final.
        """
        import re
        
        with open(original_srt, 'r') as f:
            content = f.read()
        
        # Parse SRT blocks
        blocks = re.split(r'\n\s*\n', content.strip())
        adjusted_blocks = []
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                # Extract timing
                timing_line = lines[1]
                match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', timing_line)
                
                if match:
                    start_time = self._srt_time_to_seconds(match.group(1))
                    end_time = self._srt_time_to_seconds(match.group(2))
                    
                    # Se está no primeiro vídeo, mantém o timing
                    # Se está em vídeos posteriores, adiciona o offset
                    total_duration_so_far = 0.0
                    for i, duration in enumerate(video_durations):
                        if start_time < total_duration_so_far + duration:
                            # Esta legenda pertence a este vídeo
                            if i > 0:  # Se não é o primeiro vídeo, adiciona offset
                                offset = sum(video_durations[:i])
                                start_time += offset
                                end_time += offset
                            break
                        total_duration_so_far += duration
                    
                    # Converte de volta para formato SRT
                    new_start = self._seconds_to_srt_time(start_time)
                    new_end = self._seconds_to_srt_time(end_time)
                    lines[1] = f"{new_start} --> {new_end}"
            
            adjusted_blocks.append('\n'.join(lines))
        
        # Write adjusted SRT
        with open(adjusted_srt, 'w') as f:
            f.write('\n\n'.join(adjusted_blocks))
    
    def _srt_time_to_seconds(self, time_str: str) -> float:
        """Converte SRT time format para segundos."""
        parts = time_str.split(':')
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds_parts = parts[2].split(',')
        seconds = int(seconds_parts[0])
        milliseconds = int(seconds_parts[1])
        return hours * 3600 + minutes * 60 + seconds + milliseconds / 1000
    
    def _seconds_to_srt_time(self, seconds: float) -> str:
        """Converte segundos para SRT time format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        seconds = int(seconds % 60)
        milliseconds = int((seconds - int(seconds)) * 1000)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def get_video_renderer() -> VideoRenderer:
    """Retorna o renderizador padrão: MoviePy + FFmpeg (CPU)."""
    return FFmpegCPURenderer()

