"""Tarefas do worker de geração de vídeo (Celery).

Executa o render com MoviePy/ffmpeg, faz upload do MP4 para R2 e atualiza VideoGenerationTask.
"""

from __future__ import annotations

import gc
import logging
import os
import tempfile
import time
import uuid
from typing import Any, Dict, List

from celery import Celery
from celery.signals import task_postrun

try:
    from billiard.exceptions import SoftTimeLimitExceeded as _SoftTimeLimitExceeded
except ImportError:
    _SoftTimeLimitExceeded = None  # type: ignore[misc, assignment]

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.video_generation_task import VideoGenerationTask
from app.services.generated_narration_storage import get_narration_bytes_from_r2
from app.services.generated_video_storage import save_generated_video_from_path
from app.video.domain.video_spec import parse_video_config
from app.services.stock_video_platform_settings_service import resolve_stock_video_runtime_config
from app.video.infrastructure.stock_broll_provider import StockBrollProvider
from app.video.infrastructure.video_renderer import get_video_renderer
from app.video.infrastructure.subtitle_timing import (
    build_subtitle_segments_from_paragraphs,
    split_paragraphs_into_cues,
    write_srt_file_from_segments,
)

logger = logging.getLogger(__name__)

_VIDEO_SOFT = max(60, int(settings.video_generation_soft_time_limit_seconds))
_VIDEO_HARD = max(_VIDEO_SOFT + 60, int(settings.video_generation_time_limit_seconds))

celery_app = Celery(
    "tubequant_video_worker",
    broker=(settings.redis_url or "redis://localhost:6379/0"),
)

# Limites também em env: VIDEO_GENERATION_SOFT_TIME_LIMIT_SECONDS, VIDEO_GENERATION_TIME_LIMIT_SECONDS
# Em VPS com pouca RAM (2–4GB): swap ajuda a evitar OOM durante encode.
# WorkerLostError / ``signal 9 (SIGKILL)`` no processo fork quase sempre é OOM do kernel ou limite
# do Docker (``VIDEO_WORKER_MEM_LIMIT``): o encode MoviePy+libx264 após um stock grande ainda pode
# precisar de 4GB+; o download de stock usa streaming para não duplicar o ficheiro inteiro em RAM.
#
# worker_max_tasks_per_child=1: após cada tarefa o processo filho do pool prefork termina e outro
# é criado — MoviePy/FFmpeg/Whisper retêm RSS alto no processo; ``gc`` não devolve RAM ao kernel.
# Sem reciclar, o mesmo worker fica com centenas de MB “ociosos” até atingir o limite de tarefas.
celery_app.conf.update(
    task_track_started=True,
    task_time_limit=_VIDEO_HARD,
    task_soft_time_limit=_VIDEO_SOFT,
    worker_max_tasks_per_child=1,
)


@task_postrun.connect
def _gc_after_video_task(sender: Any | None = None, **_kwargs: Any) -> None:
    """Libera referências Python após o render pesado (nativo continua só com recycle do worker)."""
    name = getattr(sender, "name", None) if sender is not None else None
    if name == "tubequant.video.generate_from_json":
        gc.collect()


@celery_app.task(
    bind=True,
    name="tubequant.video.generate_from_json",
    time_limit=_VIDEO_HARD,
    soft_time_limit=_VIDEO_SOFT,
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
    use_stock_broll: bool = False,
    stock_broll_hybrid: bool = False,
    embed_subtitles: bool = True,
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
            audio_path = _resolve_narration_path(narration_path, user_id, work_dir=tmpdir)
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

            # Geração de legendas: com áudio usa Whisper (transcreve o .mp3 = fonte da verdade); senão heurística com roteiro.
            if embed_subtitles:
                logger.info("=== INICIANDO GERAÇÃO DE LEGENDAS ===")
                logger.info("audio_path=%s, subtitles_paragraphs=%s", bool(audio_path), bool(subtitles_paragraphs))
            else:
                logger.info(
                    "Legendas desativadas (embed_subtitles=false); sem Whisper/heurística — render mais rápido."
                )

            if embed_subtitles and (audio_path or subtitles_paragraphs):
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

                # Usa serviço unificado de legendas (Whisper se disponível, senão heurística)
                try:
                    # Import lazy para evitar erro na API
                    from app.video.infrastructure.unified_subtitle_service import (
                        get_subtitle_service,
                        SubtitleMethod,
                    )
                    subtitle_service = get_subtitle_service()
                    
                    logger.info(f"Serviço de legendas disponível: {subtitle_service.whisper_available}")
                    logger.info(f"Preferência por Whisper: {subtitle_service.prefer_whisper}")
                    
                    # Fonte da verdade = áudio: model.transcribe(audio_path) → .srt com segment.text/start/end. Roteiro ignorado.
                    if audio_path:
                        logger.info("Legendas: transcrevendo .mp3 (o que a IA ouve); roteiro não usado")
                        result = subtitle_service.generate_subtitles(
                            audio_path=audio_path,
                            output_path=os.path.join(tmpdir, "subtitles.srt"),
                            method=SubtitleMethod.WHISPER,
                            max_chars=32,
                            max_words=8,
                        )
                        subtitles_path = result["output_path"]
                        logger.info("Legendas geradas a partir do áudio: %s", result)
                    elif subtitles_paragraphs and total_duration > 0:
                        logger.info("Sem áudio: usando heurística com roteiro e duração")
                        result = subtitle_service.generate_subtitles(
                            paragraphs=subtitles_paragraphs,
                            total_duration=total_duration,
                            output_path=os.path.join(tmpdir, "subtitles.srt"),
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
                            subtitles_path = os.path.join(tmpdir, "subtitles.srt")
                            write_srt_file_from_segments(segments, subtitles_path)
                            logger.info("Legendas geradas com fallback: %s segmentos", len(segments))
                    else:
                        logger.warning("Sem roteiro/duração para fallback; legendas não geradas")

            renderer = get_video_renderer()
            stock_prov = None
            if use_stock_broll:
                stock_prov = StockBrollProvider.from_resolved(
                    resolve_stock_video_runtime_config(db),
                    db=db,
                )
            output_paths = renderer.render(
                groups,
                tmpdir,
                user_id=user_id,
                audio_path=audio_path,
                subtitles_path=subtitles_path,
                progress_callback=_progress_callback,
                stock_broll=use_stock_broll,
                stock_broll_provider=stock_prov,
                stock_broll_hybrid=stock_broll_hybrid,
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
        err_text = str(exc)
        if _SoftTimeLimitExceeded is not None and isinstance(exc, _SoftTimeLimitExceeded):
            err_text = (
                f"Tempo máximo de renderização excedido (soft limit {_VIDEO_SOFT}s). "
                "Aumente VIDEO_GENERATION_SOFT_TIME_LIMIT_SECONDS e VIDEO_GENERATION_TIME_LIMIT_SECONDS no .env da API "
                "e reinicie o video_worker, ou reduza duração/cenas do vídeo."
            )
        try:
            # best-effort update
            task_uuid = uuid.UUID(task_id)
            task = db.query(VideoGenerationTask).filter(VideoGenerationTask.id == task_uuid).first()
            if task:
                task.status = "failed"
                task.current_step = "Falhou"
                task.error_message = err_text
                db.commit()
        except Exception:
            pass
        raise
    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="tubequant.video.runpod_pod_orchestrate",
    time_limit=1200,
    soft_time_limit=1100,
)
def runpod_pod_orchestrate_video_task(
    self,
    *,
    task_id: str,
    user_id: str,
    config: List[Dict[str, Any]],
    project_id: str | None = None,
    narration_path: str | None = None,
    subtitles_paragraphs: list[str] | None = None,
    embed_subtitles: bool = True,
) -> Dict[str, Any]:
    """
    Orquestra Pod RunPod: cria a partir do template, aguarda RUNNING, POST no worker HTTP
    (deve responder rápido; render longo via webhook). Encerra o pod no webhook ou em erro aqui.
    """
    import httpx

    from app.video.infrastructure.runpod_client import RunPodClient, RunPodClientError
    from app.services.video_runpod_integration_service import resolve_runpod_integration
    from app.video.infrastructure.runpod_dispatch import (
        build_runpod_render_input,
        build_runpod_webhook_url,
    )
    from app.video.infrastructure.runpod_webhook_logic import (
        apply_runpod_completion_to_task,
        parse_runpod_style_payload,
    )

    db = SessionLocal()
    pod_id: str | None = None

    def _fail(msg: str) -> None:
        try:
            tu = uuid.UUID(task_id)
            t = db.query(VideoGenerationTask).filter(VideoGenerationTask.id == tu).first()
            if t:
                t.status = "failed"
                t.current_step = "Falhou"
                t.error_message = msg[:8000]
                db.commit()
        except Exception:
            pass

    try:
        task_uuid = uuid.UUID(task_id)
        task = (
            db.query(VideoGenerationTask)
            .filter(VideoGenerationTask.id == task_uuid, VideoGenerationTask.user_id == uuid.UUID(user_id))
            .first()
        )
        if not task:
            raise RuntimeError("VideoGenerationTask não encontrada.")

        task.status = "processing"
        task.progress = 5
        task.current_step = "RunPod Pod: provisionando"
        db.commit()

        rp = resolve_runpod_integration(db)
        client = RunPodClient(
            api_key=rp.runpod_api_key,
            rest_base_url=rp.runpod_rest_base_url,
            serverless_base_url=rp.runpod_serverless_api_base_url,
        )

        pod = client.create_pod_from_template(rp.runpod_pod_template_id)
        pod_id = str(pod.get("id") or "").strip()
        if not pod_id:
            raise RunPodClientError("Resposta RunPod POST /pods sem id.")

        task.runpod_pod_id = pod_id
        task.current_step = "RunPod Pod: iniciando"
        db.commit()
        logger.info("VIDEO_RENDER_STRATEGY=runpod_pod task_id=%s pod_id=%s", task_id, pod_id)

        client.start_pod(pod_id)

        deadline = time.monotonic() + max(60, int(rp.runpod_pod_startup_timeout_seconds))
        poll = max(1.0, float(rp.runpod_pod_poll_interval_seconds))
        while time.monotonic() < deadline:
            info = client.get_pod(pod_id)
            ds = str(info.get("desiredStatus") or "").upper()
            if ds == "RUNNING":
                break
            time.sleep(poll)
        else:
            raise RuntimeError("Timeout aguardando pod RunPod em estado RUNNING.")

        task.progress = 15
        task.current_step = "RunPod Pod: enviando job"
        db.commit()

        webhook_url = build_runpod_webhook_url(db, task_id=task_id, rp=rp)
        body = build_runpod_render_input(
            task_id=task_id,
            user_id=user_id,
            config=config,
            project_id=project_id,
            narration_path=narration_path,
            subtitles_paragraphs=subtitles_paragraphs,
            tubequant_webhook_url=webhook_url,
            embed_subtitles=embed_subtitles,
        )
        port = int(rp.runpod_pod_http_port)
        path = (rp.runpod_pod_render_path or "/render").strip()
        if not path.startswith("/"):
            path = "/" + path
        worker_url = f"https://{pod_id}-{port}.proxy.runpod.net{path}"

        with httpx.Client(timeout=httpx.Timeout(120.0, connect=30.0)) as h:
            r = h.post(worker_url, json=body, headers={"Content-Type": "application/json"})

        if r.status_code >= 400:
            raise RuntimeError(f"Worker Pod HTTP {r.status_code}: {r.text[:500]}")

        if r.status_code == 202:
            task.current_step = "RunPod Pod: renderizando (webhook)"
            task.progress = 20
            db.commit()
            return {"status": "accepted", "pod_id": pod_id}

        if r.headers.get("content-type", "").startswith("application/json"):
            try:
                data = r.json()
            except Exception:
                data = {}
            st, files, err = parse_runpod_style_payload(data if isinstance(data, dict) else {})
            if st in ("FAILED", "FAILURE") or err:
                apply_runpod_completion_to_task(
                    db,
                    task_id=task_uuid,
                    output_files=None,
                    error_message=err or "Worker Pod retornou falha.",
                )
                return {"status": "failed", "pod_id": pod_id}
            if files:
                apply_runpod_completion_to_task(
                    db,
                    task_id=task_uuid,
                    output_files=files,
                    error_message=None,
                )
                return {"status": "completed", "pod_id": pod_id}

        raise RuntimeError(
            "Resposta inesperada do worker no Pod (esperado 202 ou JSON com output). "
            "Garanta que o container responde rápido e conclui via webhook."
        )

    except Exception as exc:
        logger.exception("runpod_pod_orchestrate_video_task: %s", exc)
        _fail(str(exc))
        if pod_id:
            try:
                rp2 = resolve_runpod_integration(db)
                c2 = RunPodClient(
                    api_key=rp2.runpod_api_key,
                    rest_base_url=rp2.runpod_rest_base_url,
                    serverless_base_url=rp2.runpod_serverless_api_base_url,
                )
                c2.delete_pod(pod_id)
            except Exception:
                pass
        raise
    finally:
        db.close()


def _resolve_narration_path(
    narration_path: str | None,
    user_id: str | None = None,
    *,
    work_dir: str | None = None,
) -> str | None:
    """
    Resolve narração: ficheiro em storage/audio ou, se em falta, download do R2 para work_dir.
    work_dir obrigatório para fallback R2 (ex.: tmp do render).
    """
    if not (narration_path or "").strip():
        return None
    path = (narration_path or "").strip().replace("\\", "/")
    if ".." in path or path.startswith("/"):
        return None
    base_dir = os.path.abspath("storage/audio")
    full = os.path.abspath(os.path.join(base_dir, path))
    if full.startswith(base_dir) and os.path.isfile(full):
        return full
    if not user_id or not work_dir:
        return None
    data = get_narration_bytes_from_r2(user_id, path)
    if not data:
        return None
    os.makedirs(work_dir, exist_ok=True)
    name = os.path.basename(path) or "narration.mp3"
    out = os.path.join(work_dir, name)
    with open(out, "wb") as f:
        f.write(data)
    return out


@celery_app.task(
    bind=True,
    name="tubequant.video.render_stitch",
    time_limit=_VIDEO_HARD,
    soft_time_limit=_VIDEO_SOFT,
)
def render_stitch_task(_self: Any, task_id: str, user_id: str) -> None:
    """Colagem FFmpeg por beat (stitch); implementação pesada em ``execute_render_stitch_job``."""
    from app.video.application.use_cases.render_stitch_service import execute_render_stitch_job

    execute_render_stitch_job(task_id, user_id)

