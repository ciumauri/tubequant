"""Criação automática de ficheiro ``storage_state`` Playwright (sessão vazia) quando o caminho falta."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Formato mínimo aceite por ``browser.new_context(storage_state=...)``.
_PLAYWRIGHT_EMPTY_STORAGE_STATE: dict[str, Any] = {"cookies": [], "origins": []}

# Ficheiro: dono rw, grupo r (API e meta_ai_worker no Docker usam o mesmo HOST_GID).
# Evita ``PermissionError`` quando o worker precisa de ler o JSON gravado pela API.
_STORAGE_STATE_FILE_MODE = 0o640


def _chmod_meta_ai_parent_only(parent: str) -> None:
    """Garante que o directório ``…/meta_ai`` é atravessável (x) sem alterar permissões de ``/app`` sozinho."""
    p = (parent or "").strip().rstrip(os.sep)
    if not p:
        return
    base = os.path.basename(p)
    if base != "meta_ai":
        return
    try:
        os.chmod(p, 0o755)
    except OSError:
        pass


def meta_ai_playwright_storage_basename() -> str:
    """
    Nome do ficheiro JSON (só o basename). Override: ``META_AI_STORAGE_STATE_FILENAME``.
    Por defeito ``meta_ai_session.json`` (igual ao ``make meta-ai-login`` / script de export).
    """
    raw = (os.environ.get("META_AI_STORAGE_STATE_FILENAME") or "").strip()
    if raw:
        return os.path.basename(raw.replace("\\", "/"))
    return "meta_ai_session.json"


def default_meta_ai_playwright_storage_path(settings: Any) -> str:
    """
    Caminho quando Admin/.env não definem ``META_AI_STORAGE_STATE_PATH``:

    1. ``TUBEQUANT_META_AI_STORAGE_DIR`` + ``/`` + basename (ver ``META_AI_STORAGE_STATE_FILENAME``)
    2. Pasta do ``generated_images_storage_path`` + ``/meta_ai/`` + basename
    3. ``{raiz_do_projeto_API}/meta_ai/`` + basename (raiz = directório que contém o pacote ``app``; visível no bind mount Docker)
    """
    base_name = meta_ai_playwright_storage_basename()
    env_dir = (os.environ.get("TUBEQUANT_META_AI_STORAGE_DIR") or "").strip()
    if env_dir:
        return os.path.join(os.path.abspath(env_dir), base_name)
    gen = (getattr(settings, "generated_images_storage_path", None) or "").strip()
    if gen:
        parent = os.path.dirname(os.path.abspath(gen))
        return os.path.join(parent, "meta_ai", base_name)
    # storage_state_init.py → …/app/integrations/meta_ai_playwright/ → parents[3] = apps/api (WORKDIR /app no Docker)
    api_root = Path(__file__).resolve().parents[3]
    return str(api_root / "meta_ai" / base_name)


def ensure_meta_ai_storage_state_file(path: str) -> None:
    """Garante directório e ficheiro JSON mínimo. Ignora se o ficheiro já existir."""
    path = (path or "").strip()
    if not path:
        raise ValueError("storage_state path vazio")
    path = os.path.abspath(path)
    if os.path.isfile(path):
        return
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
        _chmod_meta_ai_parent_only(parent)
    body = json.dumps(_PLAYWRIGHT_EMPTY_STORAGE_STATE, ensure_ascii=False)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
        f.write("\n")
    try:
        os.chmod(path, _STORAGE_STATE_FILE_MODE)
    except OSError:
        pass


def validate_playwright_storage_state_dict(data: Any) -> None:
    """Garante formato mínimo Playwright (``cookies`` lista; ``origins`` opcional lista)."""
    if not isinstance(data, dict):
        raise ValueError("not_object")
    if "cookies" not in data:
        raise ValueError("missing_cookies")
    if not isinstance(data["cookies"], list):
        raise ValueError("cookies_not_list")
    origins = data.get("origins")
    if origins is not None and not isinstance(origins, list):
        raise ValueError("origins_not_list")


def remap_host_apps_api_path_to_app_mount(path: str) -> str:
    """
    No Docker, ``./apps/api`` monta-se em ``/app``. Se o Admin gravou um path absoluto do host
    (…/apps/api/meta_ai/…), o contentor não tem esse ficheiro — usa-se o equivalente em ``/app/…``.
    """
    ap = os.path.abspath(os.path.expanduser((path or "").strip()))
    if not ap or os.path.isfile(ap):
        return ap
    norm = ap.replace("\\", "/")
    key = "/apps/api/"
    idx = norm.find(key)
    if idx < 0:
        return ap
    suffix = norm[idx + len(key) :].lstrip("/")
    alt = os.path.abspath(os.path.join("/app", suffix))
    if os.path.isfile(alt):
        logger.info(
            "Meta AI: storage_state a ler de %s (path configurado era do host: %s).",
            alt,
            ap,
        )
        return alt
    return ap


def resolve_meta_ai_storage_write_path(*, configured_path: str, settings: Any) -> str:
    """Caminho absoluto onde gravar ``storage_state`` (override Admin/env ou default)."""
    p = (configured_path or "").strip()
    if not p:
        p = default_meta_ai_playwright_storage_path(settings)
    return remap_host_apps_api_path_to_app_mount(os.path.abspath(os.path.expanduser(p)))


def write_meta_ai_storage_state_upload(
    path: str,
    raw: bytes,
    *,
    max_bytes: int = 4 * 1024 * 1024,
) -> None:
    """
    Valida JSON Playwright e grava atomicamente em ``path`` (admin upload).
    Levanta ``ValueError`` com código: too_large, invalid_encoding, invalid_json, not_object, ...
    """
    if len(raw) > max_bytes:
        raise ValueError("too_large")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError("invalid_encoding") from e
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError("invalid_json") from e
    validate_playwright_storage_state_dict(data)
    path = (path or "").strip()
    if not path:
        raise ValueError("path_empty")
    path = os.path.abspath(path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
        _chmod_meta_ai_parent_only(parent)
    out = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(dir=parent or None, suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(out)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        os.chmod(path, _STORAGE_STATE_FILE_MODE)
    except OSError:
        pass


def prepare_meta_ai_storage_state_path(*, configured_path: str, settings: Any) -> tuple[str, str | None]:
    """
    Resolve caminho (default se vazio), cria ficheiro vazio se necessário.

    Devolve ``(path_abs, erro_codigo)`` com ``erro_codigo`` None em caso de sucesso.
    """
    path = (configured_path or "").strip()
    if not path:
        path = default_meta_ai_playwright_storage_path(settings)
    path = remap_host_apps_api_path_to_app_mount(os.path.abspath(os.path.expanduser(path)))
    try:
        ensure_meta_ai_storage_state_file(path)
    except OSError:
        return path, "meta_ai_storage_state_create_failed"
    if not os.path.isfile(path):
        return path, "meta_ai_storage_state_not_found"
    return path, None
