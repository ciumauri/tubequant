"""Leitura/escrita de platform_settings com merge com variáveis de ambiente."""

from __future__ import annotations

import os
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform_setting import PlatformSetting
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
