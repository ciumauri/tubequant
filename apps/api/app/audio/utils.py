"""Utilitários do módulo de áudio."""
import os
from typing import Optional

from app.core.config import settings


def get_http_proxy() -> Optional[str]:
    """Retorna o primeiro proxy de TRENDS_PROXIES para requisições às APIs de áudio."""
    raw = getattr(settings, "trends_proxies", "") or os.environ.get("TRENDS_PROXIES", "") or ""
    if raw:
        first = raw.split(",")[0].strip()
        if first:
            return first
    return None


def get_noiz_proxy() -> Optional[str]:
    """Proxy para Noiz.ai. Retorna None se NOIZ_SKIP_PROXY=1 (evita timeout com proxy lento)."""
    if os.environ.get("NOIZ_SKIP_PROXY", "").lower() in ("1", "true", "yes"):
        return None
    return get_http_proxy()
