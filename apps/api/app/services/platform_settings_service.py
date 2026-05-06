"""Leitura/escrita de platform_settings com merge com variáveis de ambiente."""

from __future__ import annotations

import json
import os
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform_setting import PlatformSetting
from app.core.script_locale_catalog import (
    SCRIPT_LOCALE_CATALOG,
    VALID_SCRIPT_LOCALE_VALUES,
    catalog_subset_for_values,
)
from app.integrations.meta_ai_playwright.storage_state_init import (
    default_meta_ai_playwright_storage_path,
)
from app.video.infrastructure.video_render_strategy import (
    VideoRenderStrategy,
    resolve_video_render_strategy,
)

VIDEO_RENDER_STRATEGY_KEY = "video_render_strategy"
VIDEO_EMBED_SUBTITLES_KEY = "video_embed_subtitles"
META_AI_PLAYWRIGHT_ENABLED_KEY = "meta_ai_playwright_enabled"
META_AI_STORAGE_STATE_PATH_KEY = "meta_ai_storage_state_path"
IMAGE_PROVIDER_CLOUDFLARE_ENABLED_KEY = "image_provider_cloudflare_enabled"
IMAGE_PROVIDER_GEMINI_ENABLED_KEY = "image_provider_gemini_enabled"
HIDDEN_LLM_PROVIDER_IDS_KEY = "hidden_llm_provider_ids"
HIDDEN_AUDIO_PROVIDER_IDS_KEY = "hidden_audio_provider_ids"
# Whitelist de idiomas de roteiro/canal (JSON array de tags). Ausente = todos do catálogo.
ENABLED_SCRIPT_LOCALE_VALUES_KEY = "enabled_script_locale_values"

# IDs aceites para ocultar do catálogo (BYOK / TTS).
CANONICAL_LLM_PROVIDER_IDS: frozenset[str] = frozenset({"openai", "gemini", "groq", "anthropic"})
CANONICAL_AUDIO_PROVIDER_IDS: frozenset[str] = frozenset({"elevenlabs", "aws_polly", "noiz_ai", "kokoro"})

TTS_PROVIDER_LABELS: dict[str, str] = {
    "elevenlabs": "ElevenLabs",
    "aws_polly": "AWS Polly",
    "noiz_ai": "Noiz.ai",
    "kokoro": "Kokoro (local)",
}


def _parse_bool_setting(raw: str | None) -> bool:
    x = (raw or "").strip().lower()
    if x in ("0", "false", "no", "off"):
        return False
    return True


def _truthy_env_meta_ai_enabled() -> bool:
    raw = os.getenv("META_AI_PLAYWRIGHT_ENABLED")
    if raw is None:
        return False
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _truthy_env_image_provider_enabled(env_key: str, default: bool = True) -> bool:
    raw = os.getenv(env_key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def get_effective_image_provider_cloudflare_enabled(db: Session) -> bool:
    row = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_CLOUDFLARE_ENABLED_KEY).first()
    if row and (row.value or "").strip():
        return _parse_bool_setting(row.value)
    # default: ligado se env não disser o contrário
    return _truthy_env_image_provider_enabled("IMAGE_PROVIDER_CLOUDFLARE_ENABLED", default=True)


def get_effective_image_provider_gemini_enabled(db: Session) -> bool:
    row = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_GEMINI_ENABLED_KEY).first()
    if row and (row.value or "").strip():
        return _parse_bool_setting(row.value)
    return _truthy_env_image_provider_enabled("IMAGE_PROVIDER_GEMINI_ENABLED", default=True)


def set_image_provider_cloudflare_enabled(db: Session, enabled: bool) -> None:
    val = "true" if enabled else "false"
    row = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_CLOUDFLARE_ENABLED_KEY).first()
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=IMAGE_PROVIDER_CLOUDFLARE_ENABLED_KEY, value=val))
    db.commit()


def set_image_provider_gemini_enabled(db: Session, enabled: bool) -> None:
    val = "true" if enabled else "false"
    row = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_GEMINI_ENABLED_KEY).first()
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=IMAGE_PROVIDER_GEMINI_ENABLED_KEY, value=val))
    db.commit()


def get_image_providers_admin_view(db: Session) -> dict[str, Any]:
    """Visão Admin (merge com env): toggles para provedores de imagem do Kit Viral."""
    row_cf = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_CLOUDFLARE_ENABLED_KEY).first()
    if row_cf and (row_cf.value or "").strip():
        cf = _parse_bool_setting(row_cf.value)
        cf_src: Literal["database", "environment"] = "database"
    else:
        cf = _truthy_env_image_provider_enabled("IMAGE_PROVIDER_CLOUDFLARE_ENABLED", default=True)
        cf_src = "environment"

    row_g = db.query(PlatformSetting).filter(PlatformSetting.key == IMAGE_PROVIDER_GEMINI_ENABLED_KEY).first()
    if row_g and (row_g.value or "").strip():
        g = _parse_bool_setting(row_g.value)
        g_src: Literal["database", "environment"] = "database"
    else:
        g = _truthy_env_image_provider_enabled("IMAGE_PROVIDER_GEMINI_ENABLED", default=True)
        g_src = "environment"

    return {
        "cloudflare_enabled": cf,
        "cloudflare_enabled_source": cf_src,
        "gemini_enabled": g,
        "gemini_enabled_source": g_src,
    }


def get_effective_meta_ai_playwright_enabled(db: Session) -> bool:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_PLAYWRIGHT_ENABLED_KEY)
        .first()
    )
    if row and (row.value or "").strip():
        return _parse_bool_setting(row.value)
    en = bool(settings.meta_ai_playwright_enabled)
    if not en:
        en = _truthy_env_meta_ai_enabled()
    return en


def get_effective_meta_ai_storage_state_path(db: Session) -> str:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_STORAGE_STATE_PATH_KEY)
        .first()
    )
    if row and (row.value or "").strip():
        return (row.value or "").strip()
    p = (settings.meta_ai_storage_state_path or "").strip()
    if not p:
        p = (os.getenv("META_AI_STORAGE_STATE_PATH") or "").strip()
    return p


def get_meta_ai_playwright_admin_view(
    db: Session,
) -> tuple[bool, Literal["database", "environment"], str, Literal["database", "environment"]]:
    row_e = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_PLAYWRIGHT_ENABLED_KEY)
        .first()
    )
    if row_e and (row_e.value or "").strip():
        eff_e = _parse_bool_setting(row_e.value)
        src_e: Literal["database", "environment"] = "database"
    else:
        eff_e = bool(settings.meta_ai_playwright_enabled) or _truthy_env_meta_ai_enabled()
        src_e = "environment"

    row_p = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_STORAGE_STATE_PATH_KEY)
        .first()
    )
    if row_p and (row_p.value or "").strip():
        eff_p = (row_p.value or "").strip()
        src_p: Literal["database", "environment"] = "database"
    else:
        eff_p = (settings.meta_ai_storage_state_path or "").strip()
        if not eff_p:
            eff_p = (os.getenv("META_AI_STORAGE_STATE_PATH") or "").strip()
        src_p = "environment"

    return eff_e, src_e, eff_p, src_p


def set_meta_ai_playwright_enabled(db: Session, enabled: bool) -> None:
    val = "true" if enabled else "false"
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_PLAYWRIGHT_ENABLED_KEY)
        .first()
    )
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=META_AI_PLAYWRIGHT_ENABLED_KEY, value=val))
    db.commit()


def set_meta_ai_storage_state_path(db: Session, path: str | None) -> None:
    """String vazia ou só espaços remove o registo no banco (volta ao .env)."""
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == META_AI_STORAGE_STATE_PATH_KEY)
        .first()
    )
    p = (path or "").strip()
    if not p:
        if row:
            db.delete(row)
            db.commit()
        return
    if row:
        row.value = p
    else:
        db.add(PlatformSetting(key=META_AI_STORAGE_STATE_PATH_KEY, value=p))
    db.commit()


def build_meta_ai_playwright_admin_response(db: Session) -> dict[str, Any]:
    eff_e, src_e, eff_p, src_p = get_meta_ai_playwright_admin_view(db)
    base = (settings.meta_ai_base_url or "").strip() or "https://www.meta.ai/create"
    q = (settings.meta_ai_celery_queue or "meta_ai").strip() or "meta_ai"
    configured = (eff_p or "").strip()
    resolved = configured if configured else default_meta_ai_playwright_storage_path(settings)
    resolved_abs = os.path.abspath(resolved)
    return {
        "meta_ai_playwright_enabled": eff_e,
        "meta_ai_playwright_enabled_source": src_e,
        "meta_ai_storage_state_path": eff_p,
        "meta_ai_storage_state_path_source": src_p,
        "meta_ai_storage_state_resolved_path": resolved_abs,
        "storage_state_file_exists": os.path.isfile(resolved_abs),
        "meta_ai_headless": bool(getattr(settings, "meta_ai_headless", True)),
        "meta_ai_base_url": base,
        "meta_ai_celery_queue": q,
        "documentation_repo_path": "docs/META_AI_PLAYWRIGHT_PROVIDER.md",
    }


def get_effective_video_render_strategy(db: Session) -> VideoRenderStrategy:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_RENDER_STRATEGY_KEY)
        .first()
    )
    raw = (row.value.strip() if row and row.value else "") or settings.video_render_strategy
    return resolve_video_render_strategy(raw)


def get_video_render_strategy_admin_view(db: Session) -> tuple[str, str]:
    """
    Retorna (valor_efetivo_normalizado, origem).
    origem: "database" se há linha na tabela; senão "environment".
    """
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_RENDER_STRATEGY_KEY)
        .first()
    )
    if row and (row.value or "").strip():
        v = resolve_video_render_strategy(row.value)
        return v.value, "database"
    v = resolve_video_render_strategy(settings.video_render_strategy)
    return v.value, "environment"


def normalize_video_render_strategy_for_admin(strategy_value: str) -> str:
    """Aceita apenas valores canónicos ou aliases explícitos; rejeita lixo."""
    s = (strategy_value or "").strip().lower()
    aliases = {
        "local": "local",
        "cpu": "local",
        "local_stock": "local_stock",
        "stock": "local_stock",
        "local_broll": "local_stock",
        "celery_stock": "local_stock",
        "local_stock_hybrid": "local_stock_hybrid",
        "stock_hybrid": "local_stock_hybrid",
        "hybrid": "local_stock_hybrid",
        "local_stock_mixed": "local_stock_hybrid",
        "runpod_serverless": "runpod_serverless",
        "serverless": "runpod_serverless",
        "runpod_gpu_serverless": "runpod_serverless",
        "runpod_pod": "runpod_pod",
        "pod": "runpod_pod",
        "runpod_gpu_pod": "runpod_pod",
    }
    if s not in aliases:
        raise ValueError(
            "Estratégia inválida. Use: local, local_stock, local_stock_hybrid, runpod_serverless ou runpod_pod."
        )
    return aliases[s]


def set_video_render_strategy(db: Session, strategy_value: str) -> str:
    s = normalize_video_render_strategy_for_admin(strategy_value)
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_RENDER_STRATEGY_KEY)
        .first()
    )
    if row:
        row.value = s
    else:
        db.add(PlatformSetting(key=VIDEO_RENDER_STRATEGY_KEY, value=s))
    db.commit()
    return s


def get_effective_video_embed_subtitles(db: Session) -> bool:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_EMBED_SUBTITLES_KEY)
        .first()
    )
    if row and (row.value or "").strip():
        return _parse_bool_setting(row.value)
    return bool(settings.video_embed_subtitles)


def get_video_embed_subtitles_admin_view(db: Session) -> tuple[bool, str]:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_EMBED_SUBTITLES_KEY)
        .first()
    )
    if row and (row.value or "").strip():
        return _parse_bool_setting(row.value), "database"
    return bool(settings.video_embed_subtitles), "environment"


def set_video_embed_subtitles(db: Session, embed: bool) -> bool:
    val = "true" if embed else "false"
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == VIDEO_EMBED_SUBTITLES_KEY)
        .first()
    )
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=VIDEO_EMBED_SUBTITLES_KEY, value=val))
    db.commit()
    return embed


def _parse_hidden_id_json(raw: str | None) -> set[str]:
    if not raw or not str(raw).strip():
        return set()
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return {str(x).strip().lower() for x in data if str(x).strip()}
    except json.JSONDecodeError:
        pass
    return set()


def _set_json_list_setting(db: Session, key: str, ids: list[str]) -> None:
    val = json.dumps(ids, ensure_ascii=False)
    row = db.query(PlatformSetting).filter(PlatformSetting.key == key).first()
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=key, value=val))
    db.commit()


def get_hidden_llm_provider_ids(db: Session) -> set[str]:
    row = db.query(PlatformSetting).filter(PlatformSetting.key == HIDDEN_LLM_PROVIDER_IDS_KEY).first()
    return _parse_hidden_id_json(row.value if row else None) & CANONICAL_LLM_PROVIDER_IDS


def set_hidden_llm_provider_ids(db: Session, ids: list[str]) -> list[str]:
    cleaned = sorted({x.strip().lower() for x in ids if x.strip() and x.strip().lower() in CANONICAL_LLM_PROVIDER_IDS})
    _set_json_list_setting(db, HIDDEN_LLM_PROVIDER_IDS_KEY, cleaned)
    return cleaned


def get_hidden_audio_provider_ids(db: Session) -> set[str]:
    row = db.query(PlatformSetting).filter(PlatformSetting.key == HIDDEN_AUDIO_PROVIDER_IDS_KEY).first()
    return _parse_hidden_id_json(row.value if row else None) & CANONICAL_AUDIO_PROVIDER_IDS


def set_hidden_audio_provider_ids(db: Session, ids: list[str]) -> list[str]:
    cleaned = sorted({x.strip().lower() for x in ids if x.strip() and x.strip().lower() in CANONICAL_AUDIO_PROVIDER_IDS})
    _set_json_list_setting(db, HIDDEN_AUDIO_PROVIDER_IDS_KEY, cleaned)
    return cleaned


def get_enabled_script_locale_values_raw(db: Session) -> list[str] | None:
    """
    Lista explícita na BD (whitelist). None = não há restrição persistente (usa catálogo completo).
    Lista vazia nunca deve ser persistida (validação no PUT).
    """
    row = db.query(PlatformSetting).filter(
        PlatformSetting.key == ENABLED_SCRIPT_LOCALE_VALUES_KEY
    ).first()
    if not row or not (row.value or "").strip():
        return None
    try:
        data = json.loads(row.value)
        if not isinstance(data, list):
            return None
        out = [str(x).strip() for x in data if str(x).strip()]
        out = [x for x in out if x in VALID_SCRIPT_LOCALE_VALUES]
        return out or None
    except json.JSONDecodeError:
        return None


def get_effective_script_locale_catalog(db: Session) -> list[dict[str, str]]:
    """Entradas {value, label} mostradas na app (selectores de roteiro / lançamento)."""
    raw = get_enabled_script_locale_values_raw(db)
    if raw is None:
        return list(SCRIPT_LOCALE_CATALOG)
    return catalog_subset_for_values(raw)


def get_effective_script_locale_value_set(db: Session) -> frozenset[str]:
    """Conjunto de valores permitidos em APIs (geração e script_locale)."""
    return frozenset(e["value"] for e in get_effective_script_locale_catalog(db))


def set_enabled_script_locale_values(db: Session, values: list[str]) -> list[dict[str, str]]:
    """Persiste whitelist; deve ter pelo menos um valor canónico."""
    cleaned = []
    for x in values:
        s = str(x).strip()
        if s in VALID_SCRIPT_LOCALE_VALUES and s not in cleaned:
            cleaned.append(s)
    if len(cleaned) < 1:
        raise ValueError("Selecione pelo menos um idioma.")
    if len(cleaned) >= len(VALID_SCRIPT_LOCALE_VALUES):
        row = db.query(PlatformSetting).filter(
            PlatformSetting.key == ENABLED_SCRIPT_LOCALE_VALUES_KEY
        ).first()
        if row:
            db.delete(row)
            db.commit()
        return list(SCRIPT_LOCALE_CATALOG)
    val = json.dumps(cleaned, ensure_ascii=False)
    row = db.query(PlatformSetting).filter(
        PlatformSetting.key == ENABLED_SCRIPT_LOCALE_VALUES_KEY
    ).first()
    if row:
        row.value = val
    else:
        db.add(PlatformSetting(key=ENABLED_SCRIPT_LOCALE_VALUES_KEY, value=val))
    db.commit()
    return catalog_subset_for_values(cleaned)


def build_script_locales_admin_payload(db: Session) -> dict[str, Any]:
    raw = get_enabled_script_locale_values_raw(db)
    effective = get_effective_script_locale_catalog(db)
    restricted = raw is not None
    return {
        "catalog": list(SCRIPT_LOCALE_CATALOG),
        "enabled_values": [e["value"] for e in effective],
        "restriction_active": restricted,
        "enabled_values_source": "database" if restricted else "default_all",
    }


def build_provider_catalog_admin_payload(
    db: Session,
    llm_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    llm_rows: saída de HybridLLMService.get_available_providers() (já sem RunPod).
    """
    hidden_l = get_hidden_llm_provider_ids(db)
    hidden_a = get_hidden_audio_provider_ids(db)
    llm_out = []
    for p in llm_rows:
        pid = str(p.get("name") or "").strip().lower()
        if pid not in CANONICAL_LLM_PROVIDER_IDS:
            continue
        llm_out.append(
            {
                "id": pid,
                "display_name": p.get("display_name") or pid,
                "visible": pid not in hidden_l,
            }
        )
    llm_out.sort(key=lambda x: x["id"])
    tts_out = []
    for pid in sorted(CANONICAL_AUDIO_PROVIDER_IDS):
        tts_out.append(
            {
                "id": pid,
                "name": TTS_PROVIDER_LABELS.get(pid, pid),
                "visible": pid not in hidden_a,
            }
        )
    return {
        "llm_providers": llm_out,
        "tts_providers": tts_out,
        "hidden_llm_provider_ids": sorted(hidden_l),
        "hidden_audio_provider_ids": sorted(hidden_a),
    }
