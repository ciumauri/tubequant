"""Utilitários do módulo de áudio."""
import os
import stat
from typing import Optional

from app.core.config import settings

# Pastas de narração: modo explícito para permitir apagar depois (rmdir após R2).
# No Windows, só-leitura no directório faz o Explorer mostrar “cadeado” e falhar rmdir.
_AUDIO_DIR_MODE = 0o755


def ensure_audio_output_dir(directory: str) -> None:
    """
    Garante que o directório existe com permissões de escrita para o processo.
    Evita pastas de projeto criadas como só-leitura (Windows) ou demasiado restritivas (umask).
    """
    if not directory or directory == ".":
        return
    path = os.path.abspath(directory)
    os.makedirs(path, mode=_AUDIO_DIR_MODE, exist_ok=True)
    try:
        if os.name == "nt":
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
        else:
            os.chmod(path, _AUDIO_DIR_MODE)
    except OSError:
        pass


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
