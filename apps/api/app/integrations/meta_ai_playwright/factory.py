"""Resolve o port Meta AI; fase 0 devolve sempre adaptador nulo (Playwright na fase 1+)."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from app.integrations.meta_ai_playwright.null_adapter import NullMetaAiAdapter
from app.integrations.meta_ai_playwright.port import MetaAiGenerationPort

if TYPE_CHECKING:
    from app.core.config import Settings


def _truthy_env(raw: str | None) -> bool:
    if raw is None:
        return False
    return raw.strip().lower() in ("1", "true", "yes", "on")


def get_meta_ai_generation_port(settings: "Settings | None" = None) -> MetaAiGenerationPort:
    """
    Devolve o adaptador de geração Meta AI.

    Com feature ligada e ficheiro ``storage_state`` válido: ``MetaAiPlaywrightAdapter`` (imagem;
    vídeo ainda ``meta_ai_video_not_implemented``). Caso contrário: ``NullMetaAiAdapter``.

    Se ``settings`` for passado explicitamente (ex.: testes), **não** se usa ``os.environ`` para
    activar o modo; só o objecto conta. Com ``settings=None``, aplicam-se fallbacks de env.
    """
    # Import tardio evita ciclo se Settings importar integrações no futuro
    from app.core.config import settings as app_settings

    use_env = settings is None
    s = settings if settings is not None else app_settings

    enabled = bool(s.meta_ai_playwright_enabled)
    if not enabled and use_env:
        enabled = _truthy_env(os.getenv("META_AI_PLAYWRIGHT_ENABLED"))

    if not enabled:
        return NullMetaAiAdapter(erro_codigo="meta_ai_disabled")

    path = (s.meta_ai_storage_state_path or "").strip()
    if not path and use_env:
        path = (os.getenv("META_AI_STORAGE_STATE_PATH") or "").strip()
    if not path:
        return NullMetaAiAdapter(erro_codigo="meta_ai_missing_storage_state")

    if not os.path.isfile(path):
        return NullMetaAiAdapter(erro_codigo="meta_ai_storage_state_not_found")

    from app.integrations.meta_ai_playwright.playwright_adapter import MetaAiPlaywrightAdapter
    from app.integrations.meta_ai_playwright.storage_sink import TubequantMetaStorageSink

    headless = bool(getattr(s, "meta_ai_headless", True))
    base_url = (getattr(s, "meta_ai_base_url", None) or "https://www.meta.ai/create").strip()

    return MetaAiPlaywrightAdapter(
        path,
        TubequantMetaStorageSink(),
        headless=headless,
        base_url=base_url or "https://www.meta.ai/create",
    )
