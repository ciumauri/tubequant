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
from app.video.domain.video_spec import parse_video_config
from app.video.infrastructure.video_renderer import get_video_renderer
from app.video.infrastructure.subtitle_timing import (
    build_subtitle_segments_from_paragraphs,
    build_word_segments_from_subtitle_segments,
    split_paragraphs_into_cues,
    write_ass_word_highlight,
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
    task_time_limit=60 * 120,  # 120 min (hard limit)
    task_soft_time_limit=60 * 115,  # 115 min (SoftTimeLimitExceeded para cleanup antes do hard kill)
    # Um job de vídeo por vez por processo; evita N workers carregando Whisper + MoviePy (OOM / SIGTERM).
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)


@celery_app.task(
    bind=True,
    name="tubequant.video.generate_from_json",
    time_limit=60 * 120,  # 120 min hard (sobrescreve conf global no worker)
    soft_time_limit=60 * 115,  # 115 min soft
)
def generate_video_from_json_task(
    self,
    *,
    task_id: str,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: str | None = None,
    narration_path: str | None = None,
    subtitles_paragraphs: list[str] | None = None,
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
            subtitles_path: str | None = None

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

            # Legendas: se o cliente manda parágrafos + duração, heurística (rápida, alinhada ao roteiro).
            # Whisper só quando não há parágrafos ou quando VIDEO_SUBTITLES_USE_WHISPER=1 (sincronia com o áudio falado).
            logger.info("=== INICIANDO GERAÇÃO DE LEGENDAS ===")
            logger.info("audio_path=%s, subtitles_paragraphs=%s", bool(audio_path), bool(subtitles_paragraphs))

            if audio_path or subtitles_paragraphs:
                # Duração base: preferir duração real do áudio; fallback soma do config.
                total_duration = 0.0
                if audio_path:
                    try:
                        from moviepy.editor import AudioFileClip  # noqa: PLC0415

                        a = AudioFileClip(audio_path)
                        try:
                            total_duration = float(a.duration or 0.0)
                        finally:
                            a.close()
                    except Exception:
                        total_duration = 0.0
                if total_duration <= 0:
                    for g in groups:
                        for s in g.scenes:
                            for el in s.elements:
                                total_duration += float(el.duration)

                paras_ok = bool(
                    subtitles_paragraphs
                    and any(str(p).strip() for p in subtitles_paragraphs)
                )
                force_whisper = os.environ.get("VIDEO_SUBTITLES_USE_WHISPER", "").lower() in (
                    "1",
                    "true",
                    "yes",
                )

                # Usa serviço unificado de legendas (Whisper se disponível, senão heurística)
                try:
                    # Import lazy para evitar erro na API
                    from app.video.infrastructure.unified_subtitle_service import (
                        get_subtitle_service,
                        SubtitleMethod,
                    )
                    subtitle_service = get_subtitle_service()

                    logger.info("Serviço de legendas disponível: %s", subtitle_service.whisper_available)
                    logger.info("Preferência por Whisper: %s", subtitle_service.prefer_whisper)

                    if paras_ok and total_duration > 0 and not force_whisper:
                        logger.info(
                            "Legendas: heurística com parágrafos do cliente (rápido). "
                            "Para transcrever o .mp3 com Whisper, defina VIDEO_SUBTITLES_USE_WHISPER=1."
                        )
                        result = subtitle_service.generate_subtitles(
                            paragraphs=subtitles_paragraphs,
                            total_duration=total_duration,
                            output_path=os.path.join(tmpdir, "subtitles.ass"),
                            method=SubtitleMethod.HEURISTIC,
                            max_chars=32,
                            max_words=8,
                        )
                        subtitles_path = result["output_path"]
                        logger.info("Legendas geradas com heurística: %s", result)
                    elif audio_path:
                        logger.info(
                            "Legendas: transcrevendo .mp3 com Whisper (roteiro ignorado neste modo)"
                        )
                        result = subtitle_service.generate_subtitles(
                            audio_path=audio_path,
                            output_path=os.path.join(tmpdir, "subtitles.ass"),
                            method=SubtitleMethod.WHISPER,
                            max_chars=32,
                            max_words=8,
                        )
                        subtitles_path = result["output_path"]
                        logger.info("Legendas geradas a partir do áudio: %s", result)
                    elif paras_ok and total_duration > 0:
                        logger.info("Sem áudio: heurística com roteiro e duração")
                        result = subtitle_service.generate_subtitles(
                            paragraphs=subtitles_paragraphs,
                            total_duration=total_duration,
                            output_path=os.path.join(tmpdir, "subtitles.ass"),
                            method=SubtitleMethod.HEURISTIC,
                            max_chars=32,
                            max_words=8,
                        )
                        subtitles_path = result["output_path"]
                        logger.info("Legendas geradas com heurística: %s", result)
                    else:
                        logger.warning("Sem áudio nem parágrafos/duração: legendas não geradas")
                        
                except Exception as e:
                    logger.error("ERRO NO SERVIÇO UNIFICADO: %s: %s", type(e).__name__, e)
                    logger.exception("Stack trace completo:")
                    if subtitles_paragraphs and total_duration > 0:
                        logger.warning("Fallback: heurística com roteiro")
                        cues = split_paragraphs_into_cues(subtitles_paragraphs, max_chars=32)
                        segments = build_subtitle_segments_from_paragraphs(
                            cues,
                            total_duration=total_duration,
                            min_segment_duration=3.0,
                            max_segment_duration=8.0,
                        )
                        if segments:
                            subtitles_path = os.path.join(tmpdir, "subtitles.ass")
                            word_segments = build_word_segments_from_subtitle_segments(segments)
                            write_ass_word_highlight(word_segments, subtitles_path, window_words=8)
                            logger.info("Legendas geradas com fallback: %s segmentos", len(segments))
                    else:
                        logger.warning("Sem roteiro/duração para fallback; legendas não geradas")

            renderer = get_video_renderer()
            output_paths = renderer.render(
                groups,
                tmpdir,
                user_id=user_id,
                audio_path=audio_path,
                subtitles_path=subtitles_path,
                progress_callback=_progress_callback,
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

