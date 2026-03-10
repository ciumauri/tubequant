"""
Cliente para o Cloudflare Image Worker (geração de imagens via Workers AI).
Ref: https://github.com/syednomishah/cloudflare-image-worker
API: POST com body { "prompt": "..." }, Authorization: Bearer <API_KEY>, resposta = imagem JPEG.
"""
import base64
from typing import Optional

import httpx

from app.core.config import settings


def generate_image_cloudflare_worker(
    prompt: str,
    *,
    proxy_url: Optional[str] = None,
) -> Optional[str]:
    """
    Gera imagem via Cloudflare Image Worker. Retorna data URL (data:image/jpeg;base64,...)
    ou None em caso de falha.
    """
    url = (settings.cloudflare_image_worker_url or "").strip().rstrip("/")
    api_key = (settings.cloudflare_image_worker_api_key or "").strip()
    if not url or not api_key:
        return None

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
                json={"prompt": prompt},
            )
            r.raise_for_status()
            body = r.content
    except Exception:
        return None

    if not body:
        return None
    b64 = base64.b64encode(body).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"
