"""
API endpoints para estimativa avançada de ganhos.
"""
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.pro.application.use_cases import (
    EstimateChannelEarningsUseCase,
    GetCpmBenchmarksUseCase,
    GetTopEarningChannelsUseCase,
    BulkEstimateChannelsUseCase,
    CompareChannelEarningsUseCase,
)
from app.core.database import get_db
from app.repositories.channel_repository import ChannelRepository
from app.services.youtube_resolve import (
    get_channel_details,
    is_channel_id,
    resolve_handle_to_channel_id,
)
from app.utils.youtube_api import get_user_youtube_api_key

router = APIRouter(prefix="/api/earnings", tags=["earnings"])

# ID do YouTube: UC + 22 caracteres
_CHANNEL_ID_PATTERN = re.compile(r"UC[\w-]{22}")
# URL com handle: youtube.com/@NomeDoCanal
_HANDLE_URL_PATTERN = re.compile(r"youtube\.com/@([\w.-]+)", re.IGNORECASE)


def _normalize_channel_id(value: str) -> str:
    """Extrai o ID do canal (UC...) de uma URL channel/UC... ou retorna o valor."""
    if not value or not value.strip():
        return value
    s = value.strip()
    if _CHANNEL_ID_PATTERN.fullmatch(s):
        return s
    match = re.search(r"youtube\.com/channel/(UC[\w-]{22})", s, re.IGNORECASE)
    if match:
        return match.group(1)
    return s


def _extract_handle(value: str) -> Optional[str]:
    """Extrai o handle (@nome) de uma URL youtube.com/@nome ou de texto @nome."""
    if not value or not value.strip():
        return None
    s = value.strip()
    url_match = _HANDLE_URL_PATTERN.search(s)
    if url_match:
        return url_match.group(1)
    if s.startswith("@"):
        handle = s[1:].strip()
        if handle and re.match(r"^[\w.-]+$", handle):
            return handle
    return None


def _resolve_and_ensure_channel(
    channel_id: str, db: Session, youtube_api_key: Optional[str] = None
) -> tuple[str, Optional[list]]:
    """
    Normaliza channel_id, resolve handle se necessário, garante canal no DB.
    Retorna (resolved_id, topic_ids ou None). topic_ids vem de get_channel_details quando
    criamos o canal, para o estimador usar no CPM sem nova chamada à API.
    """
    channel_id = _normalize_channel_id(channel_id)
    if not is_channel_id(channel_id):
        handle = _extract_handle(channel_id)
        if handle:
            channel_id = resolve_handle_to_channel_id(handle, api_key=youtube_api_key)
    channel_repo = ChannelRepository(db)
    topic_ids = None
    if channel_repo.get_by_id(channel_id) is None:
        details = get_channel_details(channel_id, api_key=youtube_api_key)
        topic_ids = details.get("topic_ids") or None
        channel_repo.get_or_create(
            channel_id,
            title=details.get("title"),
            thumbnail_url=details.get("thumbnail_url"),
            custom_url=details.get("custom_url"),
            sub_count=details.get("sub_count"),
            view_count=details.get("view_count"),
            video_count=details.get("video_count"),
        )
    return channel_id, topic_ids


@router.get("/estimate")
def estimate_channel_earnings_by_query(
    channel_id: str = Query(..., description="ID (UC...), URL ou handle (@CazeTV)"),
    period_days: int = Query(30, ge=7, le=365, description="Período em dias"),
    country_code: Optional[str] = Query(None, description="Código do país (ISO 2)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estima ganhos de um canal. Use este endpoint com URL ou @handle (channel_id na query).
    """
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    resolved_id, topic_ids = _resolve_and_ensure_channel(channel_id, db, youtube_api_key)
    use_case = EstimateChannelEarningsUseCase(db)
    return use_case.execute(
        current_user.id, resolved_id, period_days, country_code,
        youtube_api_key=youtube_api_key, topic_ids=topic_ids,
    )


@router.get("/{channel_id}/estimate")
def estimate_channel_earnings(
    channel_id: str,
    period_days: int = Query(30, ge=7, le=365, description="Período em dias"),
    country_code: Optional[str] = Query(None, description="Código do país (ISO 2)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estima ganhos de um canal (channel_id no path; use /estimate?channel_id=... para URL ou @handle).
    """
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    resolved_id, topic_ids = _resolve_and_ensure_channel(channel_id, db, youtube_api_key)
    use_case = EstimateChannelEarningsUseCase(db)
    return use_case.execute(
        current_user.id, resolved_id, period_days, country_code,
        youtube_api_key=youtube_api_key, topic_ids=topic_ids,
    )


@router.get("/benchmarks")
def get_cpm_benchmarks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna benchmarks de CPM por nicho e país.
    Útil para entender os valores de referência usados nas estimativas.
    """
    use_case = GetCpmBenchmarksUseCase(db)
    return use_case.execute()


@router.get("/top-channels")
def get_top_earning_channels(
    limit: int = Query(20, ge=5, le=100, description="Limite de canais"),
    country_code: Optional[str] = Query(None, description="Filtrar por país"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista os canais com maiores estimativas de ganhos.
    
    - **limit**: Quantidade de canais retornados
    - **country_code**: Filtrar por país específico
    """
    use_case = GetTopEarningChannelsUseCase(db)
    return use_case.execute(current_user.id, limit=limit, country_code=country_code)


@router.post("/bulk-estimate")
def bulk_estimate_channels(
    channel_ids: List[str],
    country_code: Optional[str] = Query(None, description="Código do país"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estima ganhos para múltiplos canais ao mesmo tempo.
    
    - **channel_ids**: Lista de IDs de canais
    - **country_code**: Código ISO 2 do país (opcional)
    """
    use_case = BulkEstimateChannelsUseCase(db)
    return use_case.execute(current_user.id, channel_ids, country_code)


@router.get("/comparison/{channel1_id}/{channel2_id}")
def compare_channel_earnings(
    channel1_id: str,
    channel2_id: str,
    country_code: Optional[str] = Query(None, description="Código do país"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Compara estimativas de ganhos entre dois canais.
    """
    use_case = CompareChannelEarningsUseCase(db)
    return use_case.execute(current_user.id, channel1_id, channel2_id, country_code)
