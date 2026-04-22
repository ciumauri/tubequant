"""
Cliente da Google Custom Search JSON API (Programmable Search Engine), modo imagem.

Documentação: https://developers.google.com/custom-search/v1/using_rest
Referência REST: https://developers.google.com/custom-search/v1/reference/rest/v1/cse/list
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

CUSTOM_SEARCH_JSON_URL = "https://www.googleapis.com/customsearch/v1"


class GoogleCustomSearchError(Exception):
    """Resposta da API com corpo ``error`` ou falha HTTP."""


class GoogleCustomSearchNotConfiguredError(GoogleCustomSearchError):
    """Chave API ou ID do motor (cx) não configurados."""


def is_custom_search_configured() -> bool:
    return bool(
        (settings.google_custom_search_api_key or "").strip()
        and (settings.google_custom_search_engine_id or "").strip()
    )


async def search_images(
    *,
    query: str,
    num: int = 10,
    start: int = 1,
    safe: Optional[str] = None,
    img_size: Optional[str] = None,
    img_type: Optional[str] = None,
    img_color_type: Optional[str] = None,
    file_type: Optional[str] = None,
    rights: Optional[str] = None,
) -> Dict[str, Any]:
    """
    ``GET https://www.googleapis.com/customsearch/v1`` com ``searchType=image``.

    :param query: termos de pesquisa (obrigatório na API).
    :param num: 1–10 resultados por pedido.
    :param start: índice base 1 (paginação; ver documentação Google).
    :param safe: ex. ``active`` ou ``off``.
    :param img_size: ex. ``large``, ``medium``, ``icon``, ``xlarge``, ``xxlarge``, ``huge``.
    :param img_type: ex. ``clipart``, ``face``, ``lineart``, ``stock``, ``animated``.
    :param img_color_type: ``color``, ``gray``, ``mono``.
    :param file_type: ex. ``jpg``, ``png``, ``gif``, ``bmp``, ``svg``, ``webp``, ``ico``, ``raw``.
    :param rights: ex. ``cc_publicdomain`` — filtro de licença quando suportado.
    """
    if not is_custom_search_configured():
        raise GoogleCustomSearchNotConfiguredError(
            "Defina GOOGLE_CUSTOM_SEARCH_API_KEY e GOOGLE_CUSTOM_SEARCH_ENGINE_ID no ambiente."
        )
    q = (query or "").strip()
    if not q:
        raise GoogleCustomSearchError("O parâmetro de pesquisa (q) não pode ser vazio.")

    n = max(1, min(10, int(num)))
    st = max(1, int(start))

    params: Dict[str, Any] = {
        "key": settings.google_custom_search_api_key.strip(),
        "cx": settings.google_custom_search_engine_id.strip(),
        "q": q,
        "searchType": "image",
        "num": n,
        "start": st,
    }
    if safe:
        params["safe"] = safe.strip()
    if img_size:
        params["imgSize"] = img_size.strip()
    if img_type:
        params["imgType"] = img_type.strip()
    if img_color_type:
        params["imgColorType"] = img_color_type.strip()
    if file_type:
        params["fileType"] = file_type.strip()
    if rights:
        params["rights"] = rights.strip()

    async with httpx.AsyncClient() as client:
        resp = await client.get(CUSTOM_SEARCH_JSON_URL, params=params, timeout=30.0)

    try:
        data = resp.json()
    except Exception as exc:  # noqa: BLE001
        raise GoogleCustomSearchError(f"Resposta inválida da API: {exc}") from exc

    if isinstance(data, dict) and "error" in data:
        err = data.get("error") or {}
        msg = err.get("message") or str(data)
        code = err.get("code")
        logger.warning("Google Custom Search API error: code=%s message=%s", code, msg)
        raise GoogleCustomSearchError(msg)

    if resp.status_code >= 400:
        raise GoogleCustomSearchError(resp.text or f"HTTP {resp.status_code}")

    return data if isinstance(data, dict) else {}
