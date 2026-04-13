"""Resolve o port Meta AI; fase 0 devolve sempre adaptador nulo (Playwright quando configurado)."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from app.integrations.meta_ai_playwright.null_adapter import NullMetaAiAdapter
from app.integrations.meta_ai_playwright.port import MetaAiGenerationPort
from app.integrations.meta_ai_playwright.storage_state_init import prepare_meta_ai_storage_state_path

if TYPE_CHECKING:
    from app.core.config import Settings
    from sqlalchemy.orm import Session


def _truthy_env(raw: str | None) -> bool:
    if raw is None:
        return False
    return raw.strip().lower() in ("1", "true", "yes", "on")


def get_meta_ai_generation_port(
    settings: "Settings | None" = None,
    *,
    db: "Session | None" = None,
) -> MetaAiGenerationPort:
    """
    Devolve o adaptador de geração Meta AI.

    Com feature ligada e ficheiro ``storage_state`` válido: ``MetaAiPlaywrightAdapter`` (imagem e
    vídeo via UI). Caso contrário: ``NullMetaAiAdapter``.

    Se ``settings`` for passado explicitamente (ex.: testes), **não** se usa ``os.environ`` nem
    ``db`` para activar o modo; só o objecto ``settings`` conta.

    Com ``settings=None`` e ``db`` definido (API/worker com sessão SQLAlchemy), os valores
    efectivos vêm de ``platform_settings`` com fallback para env (ver
    ``platform_settings_service``).
    """
    # Import tardio evita ciclo se Settings importar integrações no futuro
    from app.core.config import settings as app_settings

    use_env = settings is None
    s = settings if settings is not None else app_settings

    if db is not None and use_env:
        from app.services.platform_settings_service import (
            get_effective_meta_ai_playwright_enabled,
            get_effective_meta_ai_storage_state_path,
        )

        enabled = get_effective_meta_ai_playwright_enabled(db)
        path = get_effective_meta_ai_storage_state_path(db)
    else:
        enabled = bool(s.meta_ai_playwright_enabled)
        if not enabled and use_env:
            enabled = _truthy_env(os.getenv("META_AI_PLAYWRIGHT_ENABLED"))

        path = (s.meta_ai_storage_state_path or "").strip()
        if not path and use_env:
            path = (os.getenv("META_AI_STORAGE_STATE_PATH") or "").strip()

    if not enabled:
        return NullMetaAiAdapter(erro_codigo="meta_ai_disabled")

    resolved, err = prepare_meta_ai_storage_state_path(configured_path=path, settings=s)
    if err:
        return NullMetaAiAdapter(erro_codigo=err)

    from app.integrations.meta_ai_playwright.playwright_adapter import MetaAiPlaywrightAdapter
    from app.integrations.meta_ai_playwright.storage_sink import TubequantMetaStorageSink

    headless = bool(getattr(s, "meta_ai_headless", True))
    base_url = (getattr(s, "meta_ai_base_url", None) or "https://www.meta.ai/create").strip()

    return MetaAiPlaywrightAdapter(
        resolved,
        TubequantMetaStorageSink(),
        headless=headless,
        base_url=base_url or "https://www.meta.ai/create",
    )
