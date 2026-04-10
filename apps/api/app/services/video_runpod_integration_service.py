"""
Integração RunPod + URL pública da API para webhooks.

Valores guardados em platform_settings (chave JSON) sobrescrevem o .env quando preenchidos.
Assim o admin pode configurar tudo no painel; o .env continua como fallback e para ambientes sem BD editável.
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


def get_runpod_integration_for_admin(db: Session) -> Dict[str, Any]:
    """Campos gravados no banco (vazio = herdar .env na hora do job). Segredos só como flags."""
    s = _load_stored_dict(db)

    def _opt_int(k: str) -> Optional[int]:
        if k not in s or s[k] is None or s[k] == "":
            return None
        try:
            return int(s[k])
        except (TypeError, ValueError):
            return None

    def _opt_float(k: str) -> Optional[float]:
        if k not in s or s[k] is None or s[k] == "":
            return None
        try:
            return float(s[k])
        except (TypeError, ValueError):
            return None

    return {
        "api_public_base_url": _s(s.get("api_public_base_url")),
        "runpod_serverless_endpoint_id": _s(s.get("runpod_serverless_endpoint_id")),
        "runpod_pod_template_id": _s(s.get("runpod_pod_template_id")),
        "runpod_rest_base_url": _s(s.get("runpod_rest_base_url")),
        "runpod_serverless_api_base_url": _s(s.get("runpod_serverless_api_base_url")),
        "runpod_pod_render_path": _s(s.get("runpod_pod_render_path")),
        "runpod_pod_http_port": _opt_int("runpod_pod_http_port"),
        "runpod_pod_poll_interval_seconds": _opt_float("runpod_pod_poll_interval_seconds"),
        "runpod_pod_startup_timeout_seconds": _opt_int("runpod_pod_startup_timeout_seconds"),
        "runpod_api_key_configured": bool(_s(s.get("runpod_api_key"))),
        "video_runpod_webhook_secret_configured": bool(_s(s.get("video_runpod_webhook_secret"))),
    }


def merge_runpod_integration_patch(db: Session, patch: Dict[str, Any]) -> None:
    """
    Atualiza JSON no banco. Campos omitidos ou null não alteram.
    Para limpar um campo de texto: envie string vazia "".
    runpod_api_key / video_runpod_webhook_secret: omit = manter; "" = remover do banco; valor = gravar.
    """
    current = _load_stored_dict(db)
    secret_fields = ("runpod_api_key", "video_runpod_webhook_secret")
    text_fields = (
        "api_public_base_url",
        "runpod_serverless_endpoint_id",
        "runpod_pod_template_id",
        "runpod_rest_base_url",
        "runpod_serverless_api_base_url",
        "runpod_pod_render_path",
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


def clear_runpod_integration(db: Session) -> None:
    db.query(PlatformSetting).filter(PlatformSetting.key == VIDEO_RUNPOD_INTEGRATION_KEY).delete()
    db.commit()
