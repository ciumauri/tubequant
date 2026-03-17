"""Tarefas do worker de geração de vídeo (Celery).

Executa o render com MoviePy/ffmpeg, faz upload do MP4 para R2 e atualiza VideoGenerationTask.
"""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from typing import Any, Dict, List

from celery import Celery

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.video_generation_task import VideoGenerationTask
from app.services.generated_video_storage import save_generated_video_from_path
from app.services.generated_image_storage import get_generated_image_content
from app.video.domain.video_spec import parse_video_config
from app.video.infrastructure.moviepy_video_builder import (
    build_videos_from_groups,
    build_videos_from_groups_synced_audio,
)

logger = logging.getLogger(__name__)


celery_app = Celery(
    "tubequant_video_worker",
    broker=(settings.redis_url or "redis://localhost:6379/0"),
)

# Vídeos longos (10min+): render pode levar 20–40 min. Timeout 60 min.
# Em VPS com pouca RAM (2–4GB): configurar Swap de 8GB para evitar OOM (sudo fallocate -l 8G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile).
celery_app.conf.update(
    task_track_started=True,
    task_time_limit=60 * 60,  # 60 min (hard limit)
    task_soft_time_limit=60 * 55,  # 55 min (SoftTimeLimitExceeded para cleanup antes do hard kill)
)


@celery_app.task(
    bind=True,
    name="tubequant.video.generate_from_json",
    time_limit=60 * 60,  # 60 min hard (sobrescreve conf global no worker)
    soft_time_limit=60 * 55,  # 55 min soft
)
def generate_video_from_json_task(
    self,
    *,
    task_id: str,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: str | None = None,
    narration_path: str | None = None,
) -> Dict[str, Any]:
    """
    Worker: consome job e gera MP4(s).

    `config` deve ser o JSON bruto (lista de grupos) já validável pelo `video_spec`.
    """

    db = SessionLocal()
    try:
        task_uuid = uuid.UUID(task_id)
        task = (
            db.query(VideoGenerationTask)
            .filter(VideoGenerationTask.id == task_uuid, VideoGenerationTask.user_id == uuid.UUID(user_id))
            .first()
        )
        if not task:
            raise RuntimeError("VideoGenerationTask não encontrada para este task_id/user_id.")

        task.status = "processing"
        task.progress = 5
        task.current_step = "Baixando Assets"
        db.commit()

        groups = parse_video_config(config)

        task.progress = 20
        task.current_step = "Renderizando"
        db.commit()

        with tempfile.TemporaryDirectory(prefix="tubequant_video_") as tmpdir:
            audio_path = _resolve_narration_path(narration_path)

            def _progress_callback(render_pct: int) -> None:
                # Mapeia 0–100 do render para 20–95 no task (0–20 = preparar, 95–100 = upload)
                pct = 20 + int((render_pct * 75) / 100)
                try:
                    t = db.query(VideoGenerationTask).filter(
                        VideoGenerationTask.id == task_uuid,
                        VideoGenerationTask.user_id == uuid.UUID(user_id),
                    ).first()
                    if t and t.progress != pct:
                        t.progress = min(95, pct)
                        t.current_step = "Renderizando"
                        db.commit()
                        logger.info("Video render progress: %s%% (task %s%%)", render_pct, pct)
                except Exception:
                    pass

            if audio_path:
                output_paths = _run_render_synced_audio(
                    groups, tmpdir, user_id=user_id, audio_path=audio_path, progress_callback=_progress_callback
                )
            else:
                output_paths = _run_render(
                    groups, tmpdir, user_id=user_id, progress_callback=_progress_callback
                )

            # Upload para storage (R2 ou FS). Retorna IDs; expostos via endpoint /api/video/generated-video/{id}
            output_ids: list[str] = []
            for p in output_paths:
                vid = save_generated_video_from_path(p, user_id, project_id=project_id)
                if vid:
                    output_ids.append(vid)

        if not output_ids:
            raise RuntimeError("Falha ao salvar vídeos no storage (R2/filesystem).")

        task.output_files = [f"/api/video/generated-video/{vid}" for vid in output_ids]
        task.progress = 100
        task.status = "completed"
        task.current_step = "Finalizado"
        db.commit()

        return {"output_files": task.output_files}

    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao gerar vídeo: %s", exc)
        try:
            # best-effort update
            task_uuid = uuid.UUID(task_id)
            task = db.query(VideoGenerationTask).filter(VideoGenerationTask.id == task_uuid).first()
            if task:
                task.status = "failed"
                task.current_step = "Falhou"
                task.error_message = str(exc)
                db.commit()
        except Exception:
            pass
        raise
    finally:
        db.close()


def _resolve_narration_path(narration_path: str | None) -> str | None:
    """Resolve path relativo da narração (ex.: narration_async_xxx.mp3) para path absoluto em storage/audio."""
    if not (narration_path or "").strip():
        return None
    path = (narration_path or "").strip()
    if ".." in path or path.startswith("/"):
        return None
    base_dir = os.path.abspath("storage/audio")
    full = os.path.abspath(os.path.join(base_dir, path))
    if not full.startswith(base_dir) or not os.path.isfile(full):
        return None
    return full


def _merge_audio_into_video(output_paths: list[str], audio_path: str, tmpdir: str) -> list[str]:
    """Mescla narração no primeiro vídeo (igual video_editing_api): set_audio e ajuste de velocidade se necessário."""
    from moviepy.editor import AudioFileClip, VideoFileClip, vfx  # noqa: PLC0415

    video_path = output_paths[0]
    merged_path = os.path.join(tmpdir, "with_audio.mp4")
    video = VideoFileClip(video_path)
    audio = AudioFileClip(audio_path)
    try:
        if abs(video.duration - audio.duration) > 0.5:
            speed_factor = video.duration / audio.duration
            video = video.fx(vfx.speedx, factor=speed_factor)
        video = video.set_audio(audio)
        video.write_videofile(merged_path, fps=25, codec="libx264")
        video.close()
        audio.close()
        return [merged_path] + list(output_paths[1:])
    except Exception:
        video.close()
        audio.close()
        return output_paths


def _run_render(
    groups, tmpdir: str, *, user_id: str, progress_callback: object = None
) -> list[str]:
    # Executa o render (async MoviePy builder). Chamamos via event loop simples.
    import asyncio
    from io import BytesIO
    import httpx

    output_dir = os.path.join(tmpdir, "rendered")
    os.makedirs(output_dir, exist_ok=True)

    async def _image_fetcher(_: httpx.AsyncClient, src: str) -> BytesIO:
        """
        Resolve imagens de duas formas:
        - URL pública (http/https): download via httpx
        - URL interna /api/llm/generated-image/{id}: busca direto do storage (R2/FS) sem depender de auth HTTP
        """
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
        # fallback: tentar tratar src como image_id salvo
        result = get_generated_image_content(raw, user_id)
        if result:
            content, _media_type = result
            return BytesIO(content)
        raise RuntimeError(f"Src de imagem inválido ou inacessível: {src}")

    async def _go():
        return await build_videos_from_groups(
            groups,
            output_dir=output_dir,
            output_file_base="tubequant_video",
            image_fetcher=_image_fetcher,
            progress_callback=progress_callback,
        )

    return asyncio.run(_go())


def _run_render_synced_audio(
    groups, tmpdir: str, *, user_id: str, audio_path: str, progress_callback: object = None
) -> list[str]:
    """Render com áudio como mestre: duração por cena = duração do segmento de áudio, Ken Burns. Sem crossfade (evita distorção em ImageClip)."""
    import asyncio
    from io import BytesIO
    import httpx

    output_dir = os.path.join(tmpdir, "rendered")
    os.makedirs(output_dir, exist_ok=True)

    async def _image_fetcher(_: httpx.AsyncClient, src: str) -> BytesIO:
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

    async def _go():
        return await build_videos_from_groups_synced_audio(
            groups,
            output_dir=output_dir,
            audio_path=audio_path,
            output_file_base="tubequant_video",
            fps=25,
            crossfade=False,
            image_fetcher=_image_fetcher,
            progress_callback=progress_callback,
        )

    return asyncio.run(_go())

