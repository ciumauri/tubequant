"""Actualiza ``ImageGenerationTask`` quando o Kit Viral dispara Meta AI via Celery."""

from __future__ import annotations

import logging
import uuid

from app.core.database import SessionLocal
from app.models.image_generation_task import ImageGenerationTask

logger = logging.getLogger("meta_ai.celery")

# Mensagens para o utilizador no Kit (campo error_message da tarefa); código mantém-se no início para grep/logs.
_KIT_META_AI_USER_HINTS: dict[str, str] = {
    "meta_ai_login_required": (
        "A Meta exige sessão iniciada. Na raiz do repositório (com GUI): `make meta-ai-login` "
        "(primeira vez: `make meta-ai-playwright-install`) — abre o Chromium no terminal; após login, ENTER grava o JSON. "
        "Alternativa em apps/api: `python scripts/export_meta_ai_playwright_session.py`. "
        "Envie o ficheiro no Admin ou defina META_AI_STORAGE_STATE_PATH. Ver docs/META_AI_PLAYWRIGHT_PROVIDER.md §5.2."
    ),
    "meta_ai_playwright_import_error": "Playwright não está instalado no ambiente do worker.",
    "meta_ai_playwright_error": "Erro interno do Playwright ao automatizar a Meta (ver logs meta_ai.celery).",
    "meta_ai_composer_not_filled": (
        "O campo de prompt não ficou preenchido no estado da página (React). "
        "Reexporte o storage_state após login, confirme META_AI_HEADLESS e a UI em meta.ai/create; ver logs do worker."
    ),
    "meta_ai_timeout_or_ui_changed": (
        "A Meta não devolveu imagem a tempo ou mudou a página (selectors). "
        "Confirme geração manual na mesma sessão; se funcionar, reexporte storage_state e reconstrua o worker."
    ),
    "meta_ai_thumbnail_overlay_failed": (
        "A imagem Meta foi gerada mas falhou ao aplicar o texto (overlay). Verifique storage de imagens e logs do worker."
    ),
    "meta_ai_reference_storage_miss": (
        "Imagem de referência não encontrada no storage (source_image_id inválido ou outro utilizador)."
    ),
    "meta_ai_reference_file_missing": "Ficheiro de referência em falta no worker.",
    "meta_ai_reference_attach_failed": (
        "Não foi possível anexar a imagem na UI Meta (input file ou botão Upload). Reexporte sessão ou verifique meta.ai/create."
    ),
    "meta_ai_session_busy": (
        "Outra geração Meta AI ainda está a usar a mesma sessão no servidor (espera pelo lock expirou). "
        "Confirme um único serviço `meta_ai_worker` com `--concurrency=1` e Redis acessível ao worker."
    ),
    "meta_ai_scene_incomplete": (
        "A cena Meta devolveu só parte do resultado (imagem ou vídeo em falta). Verifique logs do worker e tente de novo."
    ),
}


def _format_kit_failure_message(
    erro_codigo: str | None,
    err_detail: str | None,
) -> str:
    code = (erro_codigo or "meta_ai_failed").strip() or "meta_ai_failed"
    hint = _KIT_META_AI_USER_HINTS.get(code, "")
    parts: list[str] = [code]
    if hint:
        parts.append(hint)
    if err_detail and str(err_detail).strip():
        parts.append(str(err_detail).strip()[:1500])
    return ": ".join(parts)[:2000]


def sync_meta_ai_kit_task(
    kit_task_id: str | None,
    user_id: str,
    *,
    mark_processing: bool = False,
    ok: bool = False,
    storage_id: str | None = None,
    erro_codigo: str | None = None,
    err_detail: str | None = None,
    is_video: bool = False,
    scene_bundle: bool = False,
    video_storage_id: str | None = None,
    result_metadata_extra: dict | None = None,
) -> None:
    if not (kit_task_id or "").strip():
        return
    try:
        tid = uuid.UUID((kit_task_id or "").strip())
        uid = uuid.UUID((user_id or "").strip())
    except ValueError:
        logger.warning("meta_ai kit_task: id inválido task=%s user=%s", kit_task_id, user_id)
        return

    db = SessionLocal()
    try:
        task = (
            db.query(ImageGenerationTask)
            .filter(ImageGenerationTask.id == tid, ImageGenerationTask.user_id == uid)
            .first()
        )
        if not task:
            return
        if mark_processing:
            task.status = "processing"
            task.progress = 10
            task.current_step = "Meta AI (Playwright)…"
            db.commit()
            return

        if ok and scene_bundle:
            img = (storage_id or "").strip()
            vid = (video_storage_id or "").strip()
            if img and vid:
                task.status = "completed"
                task.progress = 100
                task.current_step = "Concluído"
                u_img = f"/api/llm/generated-image/{img}"
                task.result_image_url = u_img
                task.result_download_url = u_img
                base_md: dict = {
                    "provider": "meta_ai",
                    "media": "scene_bundle",
                    "video_download_url": f"/api/video/generated-video/{vid}",
                    "scene_image_storage_id": img,
                    "scene_video_storage_id": vid,
                }
                extra = result_metadata_extra if isinstance(result_metadata_extra, dict) else None
                if extra:
                    base_md = {**base_md, **extra}
                task.result_metadata = base_md
                task.error_message = None
            else:
                task.status = "failed"
                task.progress = 0
                task.error_message = _format_kit_failure_message(
                    "meta_ai_scene_incomplete",
                    f"imagem_ok={bool(img)} video_ok={bool(vid)}",
                )
        elif ok and (storage_id or "").strip():
            sid = storage_id.strip()
            task.status = "completed"
            task.progress = 100
            task.current_step = "Concluído"
            if is_video:
                task.result_image_url = None
                task.result_download_url = f"/api/video/generated-video/{sid}"
            else:
                u = f"/api/llm/generated-image/{sid}"
                task.result_image_url = u
                task.result_download_url = u
            base_md = {"provider": "meta_ai", "media": "video" if is_video else "image"}
            extra = result_metadata_extra if isinstance(result_metadata_extra, dict) else None
            if extra:
                base_md = {**base_md, **extra}
            task.result_metadata = base_md
            task.error_message = None
        else:
            task.status = "failed"
            task.error_message = _format_kit_failure_message(erro_codigo, err_detail)
        db.commit()
    finally:
        db.close()
