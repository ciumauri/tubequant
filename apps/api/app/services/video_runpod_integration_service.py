"""
Integração RunPod + URL pública da API para webhooks.

Valores em platform_settings (JSON) fazem merge com as definições da API na resolução em tempo de execução.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform_setting import PlatformSetting

logger = logging.getLogger(__name__)

VIDEO_RUNPOD_INTEGRATION_KEY = "video_runpod_integration"


@dataclass(frozen=True)
class ResolvedRunPodIntegration:
    api_public_base_url: str
    runpod_api_key: str
    runpod_serverless_endpoint_id: str
    runpod_pod_template_id: str
    video_runpod_webhook_secret: str
    runpod_rest_base_url: str
    runpod_serverless_api_base_url: str
    runpod_pod_http_port: int
    runpod_pod_render_path: str
    runpod_pod_poll_interval_seconds: float
    runpod_pod_startup_timeout_seconds: int


def _load_stored_dict(db: Session) -> Dict[str, Any]:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_RUNPOD_INTEGRATION_KEY)
        .first()
    )
    if not row or not (row.value or "").strip():
        return {}
    try:
        data = json.loads(row.value)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        logger.warning("video_runpod_integration JSON inválido no banco; ignorando.")
        return {}


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v).strip()


def _merge_str(stored: Dict[str, Any], key: str, env_val: str) -> str:
    x = _s(stored.get(key))
    return x if x else (env_val or "").strip()


def _merge_int(stored: Dict[str, Any], key: str, env_val: int) -> int:
    raw = stored.get(key)
    if raw is None or raw == "":
        return int(env_val)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return int(env_val)


def _merge_float(stored: Dict[str, Any], key: str, env_val: float) -> float:
    raw = stored.get(key)
    if raw is None or raw == "":
        return float(env_val)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float(env_val)


def resolve_runpod_integration(db: Session) -> ResolvedRunPodIntegration:
    s = _load_stored_dict(db)
    return ResolvedRunPodIntegration(
        api_public_base_url=_merge_str(s, "api_public_base_url", settings.api_public_base_url),
        runpod_api_key=_merge_str(s, "runpod_api_key", settings.runpod_api_key),
        runpod_serverless_endpoint_id=_merge_str(
            s, "runpod_serverless_endpoint_id", settings.runpod_serverless_endpoint_id
        ),
        runpod_pod_template_id=_merge_str(s, "runpod_pod_template_id", settings.runpod_pod_template_id),
        video_runpod_webhook_secret=_merge_str(
            s, "video_runpod_webhook_secret", settings.video_runpod_webhook_secret
        ),
        runpod_rest_base_url=_merge_str(s, "runpod_rest_base_url", settings.runpod_rest_base_url),
        runpod_serverless_api_base_url=_merge_str(
            s, "runpod_serverless_api_base_url", settings.runpod_serverless_api_base_url
        ),
        runpod_pod_http_port=_merge_int(s, "runpod_pod_http_port", settings.runpod_pod_http_port),
        runpod_pod_render_path=_merge_str(s, "runpod_pod_render_path", settings.runpod_pod_render_path)
        or "/render",
        runpod_pod_poll_interval_seconds=_merge_float(
            s, "runpod_pod_poll_interval_seconds", settings.runpod_pod_poll_interval_seconds
        ),
        runpod_pod_startup_timeout_seconds=_merge_int(
            s, "runpod_pod_startup_timeout_seconds", settings.runpod_pod_startup_timeout_seconds
        ),
    )


def platform_script_runpod_api_key_configured(db: Session) -> bool:
    """True se houver chave RunPod utilizável pela refinaria de roteiro (LLM) no admin/env."""
    s = _load_stored_dict(db)
    if _s(s.get("script_runpod_api_key")):
        return True
    return bool(_s(resolve_runpod_integration(db).runpod_api_key))


def resolve_platform_script_runpod_llm_config(db: Session) -> Optional[Dict[str, Any]]:
    """
    Config sintética para HybridLLMService (RunPod Qwen+Granite) com chave da plataforma.
    Usa script_runpod_api_key no JSON se definida; senão runpod_api_key (vídeo).
    Endpoints Qwen/Granite e base serverless podem ser sobrescritos no admin.
    """
    # Enum de provedor (ex.: runpod), não o modelo ORM llm_providers.
    from app.services.hybrid_llm_service import LLMProvider

    s = _load_stored_dict(db)
    r = resolve_runpod_integration(db)
    api_key = _s(s.get("script_runpod_api_key")) or _s(r.runpod_api_key)
    if not api_key:
        return None
    custom: Dict[str, Any] = {}
    q = _s(s.get("script_qwen_endpoint_id"))
    g = _s(s.get("script_granite_endpoint_id"))
    if q:
        custom["runpod_qwen_endpoint_id"] = q
    if g:
        custom["runpod_granite_endpoint_id"] = g
    sv = _s(s.get("script_runpod_serverless_api_base_url"))
    if sv:
        custom["runpod_serverless_api_base_url"] = sv
    return {
        "config_id": "__platform_runpod__",
        "provider": LLMProvider.RUNPOD.value,
        "config_name": "RunPod (plataforma)",
        "api_key": api_key,
        "model": "runpod-qwen3-granite-dual",
        "base_url": r.runpod_serverless_api_base_url,
        "custom_settings": custom,
    }


def get_runpod_integration_for_admin(db: Session) -> Dict[str, Any]:
    """Valores efetivos (merge BD + config) para o painel admin; chaves em claro só para admin autenticado."""
    s = _load_stored_dict(db)
    r = resolve_runpod_integration(db)
    return {
        "api_public_base_url": r.api_public_base_url,
        "runpod_serverless_endpoint_id": r.runpod_serverless_endpoint_id,
        "runpod_pod_template_id": r.runpod_pod_template_id,
        "runpod_rest_base_url": r.runpod_rest_base_url,
        "runpod_serverless_api_base_url": r.runpod_serverless_api_base_url,
        "runpod_pod_render_path": r.runpod_pod_render_path,
        "runpod_pod_http_port": r.runpod_pod_http_port,
        "runpod_pod_poll_interval_seconds": r.runpod_pod_poll_interval_seconds,
        "runpod_pod_startup_timeout_seconds": r.runpod_pod_startup_timeout_seconds,
        "runpod_api_key": r.runpod_api_key,
        "video_runpod_webhook_secret": r.video_runpod_webhook_secret,
        "runpod_api_key_configured": bool(_s(s.get("runpod_api_key"))),
        "video_runpod_webhook_secret_configured": bool(_s(s.get("video_runpod_webhook_secret"))),
        # Refinaria de roteiro (LLM) — mesma platform_setting; não é BYOK do utilizador.
        "script_runpod_api_key": _s(s.get("script_runpod_api_key")),
        "script_qwen_endpoint_id": _s(s.get("script_qwen_endpoint_id")),
        "script_granite_endpoint_id": _s(s.get("script_granite_endpoint_id")),
        "script_runpod_serverless_api_base_url": _merge_str(
            s, "script_runpod_serverless_api_base_url", settings.runpod_serverless_api_base_url
        ),
        "script_runpod_api_key_configured": bool(_s(s.get("script_runpod_api_key"))),
        "platform_script_llm_ready": platform_script_runpod_api_key_configured(db),
    }


def merge_runpod_integration_patch(db: Session, patch: Dict[str, Any]) -> None:
    """
    Atualiza JSON no banco. Campos omitidos ou null não alteram.
    String vazia "" remove esse campo do JSON guardado.
    runpod_api_key / video_runpod_webhook_secret: omit = manter; "" = remover do banco; valor = gravar.
    """
    current = _load_stored_dict(db)
    secret_fields = ("runpod_api_key", "video_runpod_webhook_secret", "script_runpod_api_key")
    text_fields = (
        "api_public_base_url",
        "runpod_serverless_endpoint_id",
        "runpod_pod_template_id",
        "runpod_rest_base_url",
        "runpod_serverless_api_base_url",
        "runpod_pod_render_path",
        "script_qwen_endpoint_id",
        "script_granite_endpoint_id",
        "script_runpod_serverless_api_base_url",
    )
    int_fields = ("runpod_pod_http_port", "runpod_pod_startup_timeout_seconds")
    float_fields = ("runpod_pod_poll_interval_seconds",)

    for k in text_fields:
        if k not in patch:
            continue
        v = patch[k]
        if v is None:
            current.pop(k, None)
            continue
        if isinstance(v, str) and v.strip() == "":
            current.pop(k, None)
        else:
            current[k] = str(v).strip()

    for k in secret_fields:
        if k not in patch:
            continue
        v = patch[k]
        if v is None:
            current.pop(k, None)
            continue
        if isinstance(v, str) and v.strip() == "":
            current.pop(k, None)
        else:
            current[k] = str(v).strip()

    for k in int_fields:
        if k not in patch:
            continue
        if patch[k] is None:
            current.pop(k, None)
            continue
        try:
            current[k] = int(patch[k])
        except (TypeError, ValueError):
            pass

    for k in float_fields:
        if k not in patch:
            continue
        if patch[k] is None:
            current.pop(k, None)
            continue
        try:
            current[k] = float(patch[k])
        except (TypeError, ValueError):
            pass

    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_RUNPOD_INTEGRATION_KEY)
        .first()
    )
    payload = json.dumps(current, ensure_ascii=False)
    if row:
        row.value = payload
    else:
        db.add(PlatformSetting(key=VIDEO_RUNPOD_INTEGRATION_KEY, value=payload))
    db.commit()
