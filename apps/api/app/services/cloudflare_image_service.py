"""
Cliente para o Cloudflare Image Worker (geração de imagens via Workers AI).
Ref: https://github.com/syednomishah/cloudflare-image-worker
API: POST com body { "prompt": "..." }, Authorization: Bearer <API_KEY>, resposta = imagem JPEG.
"""
import base64
from typing import Optional

import httpx

from app.core.config import settings


# Proporções comuns para vídeo/thumbnail (width, height). Default 16:9.
ASPECT_RATIO_DIMENSIONS: dict[str, tuple[int, int]] = {
    "16:9": (1024, 576),
    "9:16": (576, 1024),
    "1:1": (1024, 1024),
}


def generate_image_cloudflare_worker(
    prompt: str,
    *,
    model: Optional[str] = None,
    aspect_ratio: Optional[str] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    proxy_url: Optional[str] = None,
) -> Optional[str]:
    """
    Gera imagem via Cloudflare Image Worker. Retorna data URL (data:image/jpeg;base64,...)
    ou None em caso de falha. aspect_ratio = "16:9" | "9:16" | "1:1" (default 16:9).
    """
    url = (settings.cloudflare_image_worker_url or "").strip().rstrip("/")
    api_key = (settings.cloudflare_image_worker_api_key or "").strip()
    if not url or not api_key:
        return None

    payload: dict = {"prompt": prompt}
    if model and (model := model.strip()):
        payload["model"] = model
    if width is not None and height is not None and 256 <= width <= 2048 and 256 <= height <= 2048:
        payload["width"] = width
        payload["height"] = height
    elif aspect_ratio and aspect_ratio.strip() in ASPECT_RATIO_DIMENSIONS:
        w, h = ASPECT_RATIO_DIMENSIONS[aspect_ratio.strip()]
        payload["width"] = w
        payload["height"] = h
    else:
        w, h = ASPECT_RATIO_DIMENSIONS["16:9"]
        payload["width"] = w
        payload["height"] = h

    proxies = None
    if (proxy_url or getattr(settings, "proxy_url", None) or "").strip():
        proxy = (proxy_url or getattr(settings, "proxy_url", "")).strip()
        proxies = {"http://": proxy, "https://": proxy}

    try:
        with httpx.Client(proxies=proxies, timeout=60.0) as client:
            r = client.post(
                url if url.endswith("/") else f"{url}/",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            r.raise_for_status()
            body = r.content
    except Exception:
        return None

    if not body:
        return None
    b64 = base64.b64encode(body).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"
