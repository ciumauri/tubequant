"""Criação automática de ficheiro ``storage_state`` Playwright (sessão vazia) quando o caminho falta."""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any

# Formato mínimo aceite por ``browser.new_context(storage_state=...)``.
_PLAYWRIGHT_EMPTY_STORAGE_STATE: dict[str, Any] = {"cookies": [], "origins": []}


def default_meta_ai_playwright_storage_path(settings: Any) -> str:
    """
    Caminho quando Admin/.env não definem ``META_AI_STORAGE_STATE_PATH``:

    1. ``TUBEQUANT_META_AI_STORAGE_DIR`` + ``/playwright_storage_state.json``
    2. Pasta do ``generated_images_storage_path`` + ``/meta_ai/playwright_storage_state.json``
    3. ``{tempdir}/tubequant_meta_ai/playwright_storage_state.json``
    """
    env_dir = (os.environ.get("TUBEQUANT_META_AI_STORAGE_DIR") or "").strip()
    if env_dir:
        return os.path.join(os.path.abspath(env_dir), "playwright_storage_state.json")
    gen = (getattr(settings, "generated_images_storage_path", None) or "").strip()
    if gen:
        parent = os.path.dirname(os.path.abspath(gen))
        return os.path.join(parent, "meta_ai", "playwright_storage_state.json")
    return os.path.join(
        tempfile.gettempdir(), "tubequant_meta_ai", "playwright_storage_state.json"
    )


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
    body = json.dumps(_PLAYWRIGHT_EMPTY_STORAGE_STATE, ensure_ascii=False)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
        f.write("\n")
    try:
        os.chmod(path, 0o600)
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
    path = os.path.abspath(path)
    try:
        ensure_meta_ai_storage_state_file(path)
    except OSError:
        return path, "meta_ai_storage_state_create_failed"
    if not os.path.isfile(path):
        return path, "meta_ai_storage_state_not_found"
    return path, None
