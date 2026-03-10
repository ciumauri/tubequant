"""
Storage local de imagens geradas (thumb e cenas).
Salva em diretório configurável; serve via GET /api/llm/generated-image/{image_id}.
O Cloudflare Worker não persiste imagens — quem persiste é a API ao receber a resposta.
"""
import base64
import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# Nome do arquivo: {user_id}_{prefix}_{uuid}.jpg (prefix = thumb | scene)
FILENAME_PATTERN = re.compile(r"^(\d+)_(thumb|scene)_([a-f0-9]{12})\.(jpg|jpeg|png)$")


def _storage_dir() -> Optional[Path]:
    path = (settings.generated_images_storage_path or "").strip()
    if not path:
        return None
    p = Path(path).resolve()
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except OSError as e:
        logger.warning("Generated images storage dir not available: %s", e)
        return None


def save_generated_image(
    image_bytes: bytes,
    user_id: int,
    prefix: str = "scene",
    *,
    extension: str = "jpg",
) -> Optional[str]:
    """
    Salva bytes da imagem no storage. Retorna o image_id (nome do arquivo sem path)
    para usar em download_url, ou None se storage desabilitado/falha.
    """
    base_dir = _storage_dir()
    if not base_dir:
        return None
    safe_prefix = "thumb" if prefix == "thumb" else "scene"
    ext = "jpg" if extension.lower() in ("jpg", "jpeg") else "png"
    name = f"{user_id}_{safe_prefix}_{uuid.uuid4().hex[:12]}.{ext}"
    path = base_dir / name
    try:
        path.write_bytes(image_bytes)
        return name
    except OSError as e:
        logger.warning("Failed to save generated image %s: %s", name, e)
        return None


def data_url_to_bytes(data_url: str) -> tuple[bytes, str]:
    """Converte data URL em (bytes, extension). extension = jpg ou png."""
    if not data_url or not data_url.startswith("data:"):
        raise ValueError("Invalid data URL")
    header, b64 = data_url.split(",", 1)
    ext = "png" if "png" in header.lower() else "jpg"
    return base64.b64decode(b64), ext


def get_generated_image_path(image_id: str, user_id: int) -> Optional[Path]:
    """
    Retorna Path do arquivo se existir e pertencer ao user_id.
    image_id deve ser o nome retornado por save_generated_image (ex: 123_thumb_abc123.jpg).
    """
    base_dir = _storage_dir()
    if not base_dir:
        return None
    if not image_id or "/" in image_id or "\\" in image_id:
        return None
    m = FILENAME_PATTERN.match(image_id.strip())
    if not m:
        return None
    file_user_id = int(m.group(1))
    if file_user_id != user_id:
        return None
    path = base_dir / image_id.strip()
    if not path.is_file():
        return None
    return path
