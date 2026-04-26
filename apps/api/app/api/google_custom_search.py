"""Endpoint autenticado: pesquisa de imagens via Google Programmable Search (Custom Search JSON API)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.google_custom_search_service import (
    GoogleCustomSearchError,
    GoogleCustomSearchNotConfiguredError,
    search_images,
)

router = APIRouter(prefix="/api/custom-search", tags=["custom-search"])


@router.get(
    "/images",
    summary="Pesquisa de imagens (Google Custom Search JSON API)",
    response_description="JSON no formato da API Google (items, searchInformation, …)",
)
async def search_google_images(
    q: str = Query(..., min_length=1, max_length=500, description="Consulta de pesquisa"),
    num: int = Query(10, ge=1, le=10, description="Número de resultados (máx. 10 por pedido)"),
    start: int = Query(1, ge=1, description="Índice do primeiro resultado (paginação; ver documentação Google)"),
    safe: Optional[str] = Query(None, description="safe search: active | off"),
    img_size: Optional[str] = Query(None, alias="imgSize", description="imgSize da API (ex. large, xlarge)"),
    img_type: Optional[str] = Query(None, alias="imgType", description="imgType da API (ex. face, clipart)"),
    img_color_type: Optional[str] = Query(
        None, alias="imgColorType", description="imgColorType: color | gray | mono"
    ),
    file_type: Optional[str] = Query(None, alias="fileType", description="Tipo de ficheiro: jpg, png, …"),
    rights: Optional[str] = Query(None, description="Filtro de licença quando aplicável"),
    current_user: User = Depends(get_current_user),
):
    """
    Encaminha para a [Custom Search JSON API](https://developers.google.com/custom-search/v1/using_rest)
    com ``searchType=image``.

    Requer ``GOOGLE_CUSTOM_SEARCH_API_KEY`` e ``GOOGLE_CUSTOM_SEARCH_ENGINE_ID`` (cx do painel Programmable Search).

    **Quota:** o free tier oferece 100 consultas/dia; acima disso é necessário faturamento no Google Cloud
    (~5 USD por 1000 pedidos até 10k/dia, conforme documentação Google).
    """
    try:
        raw = await search_images(
            query=q,
            num=num,
            start=start,
            safe=safe,
            img_size=img_size,
            img_type=img_type,
            img_color_type=img_color_type,
            file_type=file_type,
            rights=rights,
        )
    except GoogleCustomSearchNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GoogleCustomSearchError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return raw
