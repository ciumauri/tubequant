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

    Fase 0: sempre ``NullMetaAiAdapter`` com código explicativo (feature off, sem path, ou
    ``not_implemented`` quando ligado mas Playwright ainda não integrado).

    Fase 1+: quando existir ``MetaAiPlaywrightAdapter``, instanciar aqui se enabled + path válido.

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

    # Fase 1: return MetaAiPlaywrightAdapter(storage_state_path=path, ...)
    return NullMetaAiAdapter(erro_codigo="meta_ai_not_implemented")
