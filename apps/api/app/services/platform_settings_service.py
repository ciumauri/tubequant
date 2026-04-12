"""Leitura/escrita de platform_settings com merge com variáveis de ambiente."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform_setting import PlatformSetting
from app.video.infrastructure.video_render_strategy import (
    VideoRenderStrategy,
    resolve_video_render_strategy,
)

VIDEO_RENDER_STRATEGY_KEY = "video_render_strategy"
VIDEO_EMBED_SUBTITLES_KEY = "video_embed_subtitles"


def _parse_bool_setting(raw: str | None) -> bool:
    x = (raw or "").strip().lower()
    if x in ("0", "false", "no", "off"):
        return False
    return True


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
        "runpod_serverless": "runpod_serverless",
        "serverless": "runpod_serverless",
        "runpod_gpu_serverless": "runpod_serverless",
        "runpod_pod": "runpod_pod",
        "pod": "runpod_pod",
        "runpod_gpu_pod": "runpod_pod",
    }
    if s not in aliases:
        raise ValueError(
            "Estratégia inválida. Use: local, local_stock, runpod_serverless ou runpod_pod."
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
