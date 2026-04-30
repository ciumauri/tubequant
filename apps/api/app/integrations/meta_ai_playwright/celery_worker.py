"""Celery dedicado ao Meta AI (Playwright): fila isolada, concorrência 1 no Docker.

Logs: logger ``meta_ai.celery`` (prefixo estável para grep/métricas).
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import asdict
from typing import Any, Iterator

from celery import Celery

from app.core.config import settings
from app.core.database import SessionLocal
from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port
from app.integrations.meta_ai_playwright.kit_task_sync import sync_meta_ai_kit_task
from app.integrations.meta_ai_playwright.types import ResultadoMetaAi
from app.models.image_generation_task import ImageGenerationTask
from app.models.thumbnail_history import ThumbnailHistory
from app.services.generated_image_storage import (
    data_url_to_bytes,
    get_generated_image_content,
    save_generated_image,
)
from app.services.hybrid_llm_service import HybridLLMService
from app.services.image_service import ImageGenerationError, apply_text_overlay_safe_zone
from app.thumbnail.application.thumbnail_quality_guard_service import ThumbnailQualityGuardService

logger = logging.getLogger("meta_ai.celery")

META_AI_QUEUE = (settings.meta_ai_celery_queue or "meta_ai").strip() or "meta_ai"

_SOFT_IMG = max(120, int(settings.meta_ai_image_soft_time_limit_seconds))
_HARD_IMG = max(_SOFT_IMG + 60, int(settings.meta_ai_image_time_limit_seconds))

_SOFT_VID = max(300, int(settings.meta_ai_video_soft_time_limit_seconds))
_HARD_VID = max(_SOFT_VID + 60, int(settings.meta_ai_video_time_limit_seconds))

_SOFT_SCENE = max(600, int(settings.meta_ai_scene_soft_time_limit_seconds))
_HARD_SCENE = max(_SOFT_SCENE + 60, int(settings.meta_ai_scene_time_limit_seconds))

# Uma única storage_state Meta = uma conversa partilhada: sem serialização global, vários workers ou
# concorrência >1 misturam respostas no feed (vídeo de um pedido associado à imagem de outro).
_META_AI_SESSION_LOCK_KEY = "tubequant:meta_ai:playwright_session"
_META_AI_LOCK_PAD_S = 240
_META_AI_LOCK_BLOCKING_S = max(_HARD_IMG, _HARD_VID, _HARD_SCENE) + _META_AI_LOCK_PAD_S

celery_app = Celery(
    "tubequant_meta_ai",
    broker=(settings.redis_url or "redis://localhost:6379/0"),
)

celery_app.conf.update(
    task_track_started=True,
    task_default_queue=META_AI_QUEUE,
    # Evita reservar várias tarefas por worker quando há vários nós; o lock Redis serializa na mesma.
    worker_prefetch_multiplier=1,
)


def _resultado_to_dict(r: ResultadoMetaAi) -> dict[str, Any]:
    return asdict(r)


def _run_async(coro: Any) -> Any:
    return asyncio.run(coro)


def _parse_user_uuid(user_id: str) -> uuid.UUID:
    return uuid.UUID((user_id or "").strip())


def _meta_ai_apply_thumbnail_overlay(
    *,
    user_id: str,
    scene_storage_id: str,
    overlay_text: str,
    project_id: str | None,
) -> str:
    """Carrega a imagem ``scene_*`` da Meta, aplica overlay viral (PIL) e grava ``thumb_*``."""
    raw = get_generated_image_content(scene_storage_id, user_id)
    if not raw:
        raise RuntimeError("imagem_meta_nao_encontrada")
    body, mt = raw
    data_url = f"data:{mt};base64,{base64.standard_b64encode(body).decode('ascii')}"
    out_url = apply_text_overlay_safe_zone(
        data_url,
        overlay_text,
        position_mode="bottom_center",
    )
    out_bytes, ext = data_url_to_bytes(out_url)
    uid_save: int | str = _parse_user_uuid(user_id)
    new_id = save_generated_image(
        out_bytes,
        uid_save,
        "thumb",
        extension=ext,
        project_id=project_id,
    )
    if not new_id:
        raise RuntimeError("save_thumb_falhou")
    return new_id


def _meta_ai_apply_thumbnail_with_quality_guard(
    *,
    user_id: str,
    scene_storage_id: str,
    overlay_text: str,
    project_id: str | None,
    niche: str | None,
) -> tuple[str, dict[str, Any] | None]:
    """
    Igual a Cloudflare/Pro: overlay (PIL) + Thumbnail Auto-Score (Groq) + auto-fix se nota < 80.
    Sem chave Groq, só overlay (audit None). Em falha, cai no overlay simples.
    """
    raw = get_generated_image_content(scene_storage_id, user_id)
    if not raw:
        raise RuntimeError("imagem_meta_nao_encontrada")
    body, mt = raw
    data_url = f"data:{mt};base64,{base64.standard_b64encode(body).decode('ascii')}"
    enc = (getattr(settings, "encryption_key", None) or "") or "default-encryption-key-change-in-production"
    db = SessionLocal()
    try:
        llm = HybridLLMService(db, enc)
        groq_key = llm.get_user_groq_api_key(user_id)
    finally:
        db.close()
    try:
        guard = ThumbnailQualityGuardService(groq_key)
        out_url, audit = guard.run(
            data_url,
            overlay_text.strip(),
            niche=(niche or "").strip() or None,
            archetype="",
            emotion="",
        )
    except (ImageGenerationError, Exception) as exc:
        logger.exception("meta_ai: QualityGuard thumbnail: %s", exc)
        return _meta_ai_apply_thumbnail_overlay(
            user_id=user_id,
            scene_storage_id=scene_storage_id,
            overlay_text=overlay_text,
            project_id=project_id,
        ), None
    if not (out_url or "").strip():
        return _meta_ai_apply_thumbnail_overlay(
            user_id=user_id,
            scene_storage_id=scene_storage_id,
            overlay_text=overlay_text,
            project_id=project_id,
        ), None
    out_bytes, ext = data_url_to_bytes(out_url)
    uid_save: int | str = _parse_user_uuid(user_id)
    new_id = save_generated_image(
        out_bytes,
        uid_save,
        "thumb",
        extension=ext,
        project_id=project_id,
    )
    if not new_id:
        raise RuntimeError("save_thumb_falhou")
    return new_id, audit


def _record_meta_thumbnail_history(
    *,
    user_id: str,
    project_id: str | None,
    image_url: str,
    prompt_text: str,
) -> None:
    db = SessionLocal()
    try:
        record = ThumbnailHistory(
            user_id=_parse_user_uuid(user_id),
            project_id=(project_id or "").strip() or None,
            image_url=image_url,
            model_used="Meta AI",
            real_model_used=None,
            prompt_text=prompt_text,
            ctr_score=None,
            tier_at_generation="meta_ai",
        )
        db.add(record)
        db.commit()
    finally:
        db.close()


def _pop_meta_thumbnail_payload_from_kit_task(
    kit_image_task_id: str | None,
    user_id: str,
) -> tuple[str | None, dict[str, Any] | None]:
    """
    Thumbnail Meta: overlay e metadados vêm da linha ``image_generation_tasks`` (JSON),
    não dos kwargs Celery — assim workers antigos não rebentam com argumentos novos.
    """
    if not (kit_image_task_id or "").strip():
        return None, None
    try:
        tid = uuid.UUID(kit_image_task_id.strip())
        uid = uuid.UUID((user_id or "").strip())
    except ValueError:
        return None, None
    db = SessionLocal()
    try:
        row = (
            db.query(ImageGenerationTask)
            .filter(ImageGenerationTask.id == tid, ImageGenerationTask.user_id == uid)
            .first()
        )
        if not row or not isinstance(row.result_metadata, dict):
            return None, None
        md = dict(row.result_metadata)
        overlay_raw = md.pop("_meta_thumb_overlay", None)
        extras_raw = md.pop("_meta_thumb_extras", None)
        row.result_metadata = md if md else None
        db.commit()
        overlay = (overlay_raw or "").strip() if isinstance(overlay_raw, str) else ""
        extras = extras_raw if isinstance(extras_raw, dict) else None
        return (overlay if overlay else None), extras
    except Exception:
        logger.exception("meta_ai: falha ao ler _meta_thumb_* da image_generation_task")
        try:
            db.rollback()
        except Exception:
            pass
        return None, None
    finally:
        db.close()


def _temp_path_from_storage_image(
    reference_storage_image_id: str,
    user_id: str,
) -> tuple[str | None, str | None]:
    """Grava bytes do storage num temp; devolve (path, erro_codigo). O caller deve apagar o ficheiro."""
    raw = get_generated_image_content(reference_storage_image_id.strip(), user_id)
    if not raw:
        return None, "meta_ai_reference_storage_miss"
    body, mt = raw
    ext = ".png" if "png" in (mt or "").lower() else ".jpg"
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        os.write(fd, body)
    finally:
        os.close(fd)
    return path, None


def _meta_ai_redis_sync_client() -> Any | None:
    url = (settings.redis_url or "").strip()
    if not url or not getattr(settings, "enable_redis", True):
        return None
    try:
        import redis

        return redis.from_url(url, decode_responses=False)
    except Exception as exc:
        logger.warning("meta_ai: Redis (lock) init falhou: %s", exc)
        return None


@contextmanager
def _meta_ai_playwright_session_lock(*, hard_limit_seconds: int) -> Iterator[bool]:
    """
    Garante no máximo uma automação Playwright contra a sessão Meta ao mesmo tempo (toda a frota Celery).
    Sem Redis ou sem lock, regista aviso e prossegue (comportamento legado — não recomendado em produção).
    """
    client = _meta_ai_redis_sync_client()
    if client is None:
        logger.warning(
            "meta_ai: execução sem lock global Redis — risco de tarefas Meta AI em paralelo a misturar o feed."
        )
        yield True
        return
    ttl = max(600, int(hard_limit_seconds)) + _META_AI_LOCK_PAD_S
    lock = client.lock(
        _META_AI_SESSION_LOCK_KEY,
        timeout=ttl,
        blocking_timeout=_META_AI_LOCK_BLOCKING_S,
        sleep=0.25,
        thread_local=False,
    )
    acquired = False
    try:
        acquired = bool(lock.acquire(blocking=True))
    except Exception as exc:
        logger.exception("meta_ai: falha ao adquirir lock de sessão: %s", exc)
        yield False
        return
    if not acquired:
        logger.warning(
            "meta_ai: timeout a aguardar lock de sessão (%ss); outra tarefa Meta AI ainda corre?",
            _META_AI_LOCK_BLOCKING_S,
        )
        yield False
        return
    try:
        logger.info("meta_ai: lock de sessão Meta AI adquirido (pid=%s)", os.getpid())
        yield True
    finally:
        try:
            lock.release()
        except Exception as exc:
            logger.warning("meta_ai: lock release (ignorado): %s", exc)


def _metadetail(r: ResultadoMetaAi) -> str | None:
    m = r.metadados
    if not isinstance(m, dict):
        return None
    parts: list[str] = []
    if m.get("page_url"):
        parts.append(f"url={m['page_url']}")
    if m.get("hint"):
        parts.append(str(m["hint"]))
    if m.get("detail"):
        parts.append(str(m["detail"]))
    if parts:
        return " ".join(parts)[:500]
    return None


@celery_app.task(
    bind=True,
    name="tubequant.meta_ai.generate_image",
    queue=META_AI_QUEUE,
    time_limit=_HARD_IMG,
    soft_time_limit=_SOFT_IMG,
)
def meta_ai_generate_image_task(
    self,
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 480.0,
    reference_paths: list[str] | None = None,
    kit_image_task_id: str | None = None,
    **legacy_kwargs: Any,
) -> dict[str, Any]:
    if legacy_kwargs:
        logger.debug(
            "meta_ai generate_image: ignorando kwargs legados da fila: %s",
            list(legacy_kwargs.keys()),
        )
    thumbnail_overlay_text, thumbnail_extras = _pop_meta_thumbnail_payload_from_kit_task(
        kit_image_task_id, user_id
    )
    with _meta_ai_playwright_session_lock(hard_limit_seconds=_HARD_IMG) as session_ok:
        if not session_ok:
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=False,
                erro_codigo="meta_ai_session_busy",
                err_detail=None,
                is_video=False,
            )
            return _resultado_to_dict(
                ResultadoMetaAi(ok=False, erro_codigo="meta_ai_session_busy")
            )
        sync_meta_ai_kit_task(kit_image_task_id, user_id, mark_processing=True)
        logger.info(
            "meta_ai task=start op=generate_image user_id=%s prompt_len=%s queue=%s",
            user_id,
            len(prompt or ""),
            META_AI_QUEUE,
        )
        db = SessionLocal()
        try:
            port = get_meta_ai_generation_port(db=db)
            r = _run_async(
                port.gerar_imagem(
                    prompt,
                    aspect_ratio=aspect_ratio,
                    user_id=user_id,
                    project_id=project_id,
                    timeout_s=timeout_s,
                    reference_paths=reference_paths,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("meta_ai task=error op=generate_image: %s", exc)
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=False,
                erro_codigo="meta_ai_playwright_error",
                err_detail=str(exc)[:500],
                is_video=False,
            )
            return _resultado_to_dict(
                ResultadoMetaAi(
                    ok=False,
                    erro_codigo="meta_ai_playwright_error",
                    metadados={"detail": str(exc)[:500]},
                )
            )
        finally:
            db.close()

        final_storage_id = r.storage_id
        meta_extra: dict[str, Any] | None = None
        if r.ok and (thumbnail_overlay_text or "").strip() and (r.storage_id or "").strip():
            try:
                tex0 = thumbnail_extras if isinstance(thumbnail_extras, dict) else {}
                niche_for_guard = None
                if isinstance(tex0.get("niche"), str) and (tex0.get("niche") or "").strip():
                    niche_for_guard = (tex0.get("niche") or "").strip()
                final_storage_id, thumb_audit = _meta_ai_apply_thumbnail_with_quality_guard(
                    user_id=user_id,
                    scene_storage_id=r.storage_id.strip(),
                    overlay_text=thumbnail_overlay_text.strip(),
                    project_id=project_id,
                    niche=niche_for_guard,
                )
                tex = dict(tex0)
                if thumb_audit is not None:
                    tex["thumbnail_audit"] = thumb_audit
                meta_extra = {k: v for k, v in tex.items() if not str(k).startswith("_")}
                if meta_extra:
                    _record_meta_thumbnail_history(
                        user_id=user_id,
                        project_id=project_id,
                        image_url=f"/api/llm/generated-image/{final_storage_id}",
                        prompt_text=str(meta_extra.get("prompt_used") or prompt),
                    )
            except Exception as exc:
                logger.exception("meta_ai thumbnail overlay: %s", exc)
                sync_meta_ai_kit_task(
                    kit_image_task_id,
                    user_id,
                    ok=False,
                    storage_id=None,
                    erro_codigo="meta_ai_thumbnail_overlay_failed",
                    err_detail=str(exc)[:500],
                    is_video=False,
                )
                return _resultado_to_dict(
                    ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_thumbnail_overlay_failed",
                        metadados={"detail": str(exc)[:500]},
                    )
                )
        elif r.ok and isinstance(thumbnail_extras, dict) and thumbnail_extras:
            meta_extra = {k: v for k, v in thumbnail_extras.items() if not str(k).startswith("_")}

        sync_meta_ai_kit_task(
            kit_image_task_id,
            user_id,
            ok=bool(r.ok),
            storage_id=final_storage_id,
            erro_codigo=r.erro_codigo,
            err_detail=_metadetail(r),
            is_video=False,
            result_metadata_extra=meta_extra,
        )
        logger.info(
            "meta_ai task=done op=generate_image ok=%s erro_codigo=%s",
            r.ok,
            r.erro_codigo,
        )
        return _resultado_to_dict(r)


@celery_app.task(
    bind=True,
    name="tubequant.meta_ai.generate_video",
    queue=META_AI_QUEUE,
    time_limit=_HARD_VID,
    soft_time_limit=_SOFT_VID,
)
def meta_ai_generate_video_task(
    self,
    *,
    prompt: str,
    user_id: str,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    timeout_s: float = 600.0,
    reference_paths: list[str] | None = None,
    reference_storage_image_id: str | None = None,
    kit_image_task_id: str | None = None,
    **legacy_kwargs: Any,
) -> dict[str, Any]:
    if legacy_kwargs:
        logger.debug(
            "meta_ai generate_video: ignorando kwargs legados: %s",
            list(legacy_kwargs.keys()),
        )
    ref_id_trim = (reference_storage_image_id or "").strip()
    temp_ref_paths: list[str] = []
    if ref_id_trim:
        tpath, errc = _temp_path_from_storage_image(ref_id_trim, user_id)
        if errc or not tpath:
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=False,
                erro_codigo=errc or "meta_ai_reference_storage_miss",
                err_detail=None,
                is_video=True,
            )
            return _resultado_to_dict(
                ResultadoMetaAi(
                    ok=False,
                    erro_codigo=errc or "meta_ai_reference_storage_miss",
                )
            )
        temp_ref_paths.append(tpath)
    merged = [p for p in (reference_paths or []) if (p or "").strip()] + temp_ref_paths
    final_refs: list[str] | None = merged if merged else None

    try:
        with _meta_ai_playwright_session_lock(hard_limit_seconds=_HARD_VID) as session_ok:
            if not session_ok:
                sync_meta_ai_kit_task(
                    kit_image_task_id,
                    user_id,
                    ok=False,
                    erro_codigo="meta_ai_session_busy",
                    err_detail=None,
                    is_video=True,
                )
                return _resultado_to_dict(
                    ResultadoMetaAi(ok=False, erro_codigo="meta_ai_session_busy")
                )
            sync_meta_ai_kit_task(kit_image_task_id, user_id, mark_processing=True)
            logger.info(
                "meta_ai task=start op=generate_video user_id=%s prompt_len=%s queue=%s",
                user_id,
                len(prompt or ""),
                META_AI_QUEUE,
            )
            db = SessionLocal()
            try:
                port = get_meta_ai_generation_port(db=db)
                r = _run_async(
                    port.gerar_video(
                        prompt,
                        aspect_ratio=aspect_ratio,
                        user_id=user_id,
                        project_id=project_id,
                        timeout_s=timeout_s,
                        reference_paths=final_refs,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception("meta_ai task=error op=generate_video: %s", exc)
                sync_meta_ai_kit_task(
                    kit_image_task_id,
                    user_id,
                    ok=False,
                    erro_codigo="meta_ai_playwright_error",
                    err_detail=str(exc)[:500],
                    is_video=True,
                )
                return _resultado_to_dict(
                    ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_playwright_error",
                        metadados={"detail": str(exc)[:500]},
                    )
                )
            finally:
                db.close()

            meta_vid_extra: dict[str, Any] = {}
            if ref_id_trim:
                meta_vid_extra["reference_image_storage_id"] = ref_id_trim
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=bool(r.ok),
                storage_id=r.storage_id,
                erro_codigo=r.erro_codigo,
                err_detail=_metadetail(r),
                is_video=True,
                result_metadata_extra=meta_vid_extra if meta_vid_extra else None,
            )
            logger.info(
                "meta_ai task=done op=generate_video ok=%s erro_codigo=%s",
                r.ok,
                r.erro_codigo,
            )
            return _resultado_to_dict(r)
    finally:
        for p in temp_ref_paths:
            try:
                if p and os.path.isfile(p):
                    os.unlink(p)
            except OSError:
                pass


@celery_app.task(
    bind=True,
    name="tubequant.meta_ai.generate_scene",
    queue=META_AI_QUEUE,
    time_limit=_HARD_SCENE,
    soft_time_limit=_SOFT_SCENE,
)
def meta_ai_generate_scene_task(
    self,
    *,
    prompt: str,
    user_id: str,
    video_prompt: str | None = None,
    aspect_ratio: str | None = None,
    project_id: str | None = None,
    image_timeout_s: float = 480.0,
    video_timeout_s: float = 600.0,
    kit_image_task_id: str | None = None,
    **legacy_kwargs: Any,
) -> dict[str, Any]:
    if legacy_kwargs:
        logger.debug(
            "meta_ai generate_scene: ignorando kwargs legados: %s",
            list(legacy_kwargs.keys()),
        )
    with _meta_ai_playwright_session_lock(hard_limit_seconds=_HARD_SCENE) as session_ok:
        if not session_ok:
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=False,
                erro_codigo="meta_ai_session_busy",
                err_detail=None,
                is_video=False,
            )
            return _resultado_to_dict(
                ResultadoMetaAi(ok=False, erro_codigo="meta_ai_session_busy")
            )
        sync_meta_ai_kit_task(kit_image_task_id, user_id, mark_processing=True)
        logger.info(
            "meta_ai task=start op=generate_scene user_id=%s prompt_len=%s queue=%s",
            user_id,
            len(prompt or ""),
            META_AI_QUEUE,
        )
        db = SessionLocal()
        try:
            port = get_meta_ai_generation_port(db=db)
            r = _run_async(
                port.gerar_cena_imagem_e_video(
                    prompt,
                    prompt_video=video_prompt,
                    aspect_ratio=aspect_ratio,
                    timeout_imagem_s=image_timeout_s,
                    timeout_video_s=video_timeout_s,
                    user_id=user_id,
                    project_id=project_id,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("meta_ai task=error op=generate_scene: %s", exc)
            sync_meta_ai_kit_task(
                kit_image_task_id,
                user_id,
                ok=False,
                erro_codigo="meta_ai_playwright_error",
                err_detail=str(exc)[:500],
                is_video=False,
            )
            return _resultado_to_dict(
                ResultadoMetaAi(
                    ok=False,
                    erro_codigo="meta_ai_playwright_error",
                    metadados={"detail": str(exc)[:500]},
                )
            )
        finally:
            db.close()

        vid_sid: str | None = None
        if r.ok and isinstance(r.metadados, dict):
            raw = r.metadados.get("scene_video_storage_id")
            vid_sid = raw.strip() if isinstance(raw, str) and raw.strip() else None

        sync_meta_ai_kit_task(
            kit_image_task_id,
            user_id,
            ok=bool(r.ok),
            storage_id=r.storage_id,
            erro_codigo=r.erro_codigo,
            err_detail=_metadetail(r),
            is_video=False,
            scene_bundle=True,
            video_storage_id=vid_sid,
            result_metadata_extra=None,
        )
        logger.info(
            "meta_ai task=done op=generate_scene ok=%s erro_codigo=%s",
            r.ok,
            r.erro_codigo,
        )
        return _resultado_to_dict(r)
