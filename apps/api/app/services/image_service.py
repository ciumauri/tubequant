"""
Serviço de geração de imagem via Nano Banana API (Gemini image models).
Usado para thumbnails virais na Central do Kit.
"""
import logging
from typing import Any, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

NANO_BANANA_BASE = "https://api.nanobananaapi.dev/v1"
DEFAULT_MODEL = "gemini-2.5-flash-image"
DEFAULT_SIZE = "16:9"


def call_nano_banana(
    prompt: str,
    *,
    model: str = DEFAULT_MODEL,
    image_size: str = DEFAULT_SIZE,
    num: int = 1,
) -> Optional[str]:
    """
    Gera imagem via Nano Banana API. Retorna a URL da imagem ou None em caso de erro.
    """
    api_key = (settings.nano_banana_api_key or "").strip()
    if not api_key:
        logger.warning("NANO_BANANA_API_KEY não configurada")
        return None

    url = f"{NANO_BANANA_BASE}/images/generate"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "prompt": prompt[:4000],
        "num": num,
        "model": model,
        "image_size": image_size,
    }

    try:
        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            logger.warning("Nano Banana API error: %s", data.get("message"))
            return None
        inner = data.get("data") or {}
        url_or_list = inner.get("url")
        if isinstance(url_or_list, list) and url_or_list:
            return str(url_or_list[0])
        if isinstance(url_or_list, str):
            return url_or_list
        return None
    except Exception as e:
        logger.exception("Nano Banana request failed: %s", e)
        return None
