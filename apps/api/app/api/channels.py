from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from typing import Optional
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.channel import ChannelCreate, ChannelResponse, ChannelUpdate, ChannelsListResponse
from app.schemas.ranking import ChannelGradeResponse, RankingListResponse, ChannelComparisonResponse
from app.pro.application.use_cases import (
    AddChannelUseCase,
    ListMyChannelsUseCase,
    UpdateChannelUseCase,
    RefreshChannelUseCase,
    RemoveChannelUseCase,
    ListDeletedChannelsUseCase,
    GetChannelGrowthHistoryUseCase,
    GetGrowthRankingsUseCase,
    GetChannelAnalysisUseCase,
    GetChannelRankingUseCase,
    GetChannelGradeUseCase,
    GetSimilarChannelsUseCase,
    CompareChannelsUseCase,
    RunUpdateAllSnapshotsUseCase,
)
from app.core.database import get_db
from app.core.config import settings
from app.shared.exceptions import DomainException
from app.utils.youtube_api import get_user_youtube_api_key

router = APIRouter(prefix="/api/channels", tags=["channels"])


@router.post("", response_model=ChannelResponse, status_code=status.HTTP_201_CREATED)
def add_channel(
    data: ChannelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Adiciona um canal do YouTube para rastreamento (por ID). Usa API key do usuário (Configuração de Dados Híbridos) se configurada."""
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    use_case = AddChannelUseCase(db)
    return use_case.execute(current_user.id, data, youtube_api_key=youtube_api_key)


@router.get("", response_model=ChannelsListResponse)
def list_my_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Máximo de canais por página"),
    offset: int = Query(0, ge=0, description="Deslocamento para paginação"),
):
    """Lista os canais que o usuário está rastreando (com crescimento 7d e estimativa de ganhos). Suporta paginação via limit/offset."""
    use_case = ListMyChannelsUseCase(db)
    return use_case.execute(current_user.id, limit=limit, offset=offset)


@router.patch("/{channel_id}", response_model=ChannelResponse)
def update_channel(
    channel_id: str,
    data: ChannelUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (ex: categoria/nicho)."""
    use_case = UpdateChannelUseCase(db)
    return use_case.execute(channel_id, current_user.id, data)


@router.patch("/{channel_id}/refresh", response_model=ChannelResponse)
def refresh_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (título, thumbnail, inscritos) pela YouTube API e snapshot do dia. Usa API key do usuário (Configuração de Dados Híbridos) se configurada."""
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    use_case = RefreshChannelUseCase(db)
    return use_case.execute(channel_id, current_user.id, youtube_api_key=youtube_api_key)


@router.post("/jobs/update-snapshots", status_code=status.HTTP_200_OK)
def update_all_snapshots_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Endpoint para job agendado atualizar snapshots de todos os canais.
    Protegido por token (configure JOBS_TOKEN no .env).
    Pode ser chamado via cron: curl -H "X-Jobs-Token: <token>" http://api:8000/api/channels/jobs/update-snapshots
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    use_case = RunUpdateAllSnapshotsUseCase(db)
    return use_case.execute()


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um canal do seu rastreamento."""
    use_case = RemoveChannelUseCase(db)
    use_case.execute(channel_id, current_user.id)


@router.get("/deleted/list", response_model=list[ChannelResponse])
def list_deleted_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista canais excluídos/deletados que o usuário rastreava.
    Útil para identificar canais que sumiram do YouTube.
    """
    use_case = ListDeletedChannelsUseCase(db)
    return use_case.execute(current_user.id)


@router.get("/{channel_id}/growth-history", response_model=list[dict])
def get_channel_growth_history(
    channel_id: str,
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Histórico de crescimento do canal (views e subs) nos últimos N dias.
    Default: 30 dias. Min: 7, Max: 365.
    """
    use_case = GetChannelGrowthHistoryUseCase(db)
    return use_case.execute(channel_id, current_user.id, days)


@router.get("/rankings/growth", response_model=list[dict])
def get_growth_rankings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=5, le=50),
):
    """
    Rankings de canais com maior crescimento (views e subs ganhos em 7d).
    Retorna top N canais com maior crescimento.
    """
    use_case = GetGrowthRankingsUseCase(db)
    return use_case.execute(current_user.id, limit)


@router.get("/{channel_id}/analyze", response_model=dict)
def analyze_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Análise detalhada de um canal.
    Retorna métricas básicas do canal + analytics (se disponível).
    """
    use_case = GetChannelAnalysisUseCase(db)
    return use_case.execute(channel_id, current_user)


# ===== ENDPOINTS DE RANKING (SocialBlade-style) =====

@router.get("/ranking", response_model=RankingListResponse)
def get_channel_ranking(
    category: Optional[str] = Query(None, description="Filtrar por categoria"),
    country: Optional[str] = Query(None, description="Filtrar por país"),
    min_subscribers: Optional[int] = Query(None, description="Número mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Número máximo de inscritos"),
    sort_by: Optional[str] = Query("subscribers", description="Ordenar por: subscribers, views, growth, grade"),
    order: Optional[str] = Query("desc", description="Ordem: asc, desc"),
    limit: Optional[int] = Query(50, description="Limite de resultados"),
    offset: Optional[int] = Query(0, description="Offset para paginação"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca ranking de canais com filtros avançados."""
    try:
        use_case = GetChannelRankingUseCase(db)
        return use_case.execute(
            user_id=str(current_user.id),
            category=category,
            country=country,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            sort_by=sort_by,
            order=order,
            limit=limit or 50,
            offset=offset or 0,
        )
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar ranking: {str(e)}"
        )


@router.get("/{channel_id}/grade", response_model=ChannelGradeResponse)
def get_channel_grade(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calcula grade/nota do canal baseado em múltiplos fatores."""
    try:
        use_case = GetChannelGradeUseCase(db)
        return use_case.execute(channel_id, current_user.id)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao calcular grade: {str(e)}"
        )


@router.get("/{channel_id}/similar")
def get_similar_channels(
    channel_id: str,
    limit: Optional[int] = Query(10, description="Limite de canais similares"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca canais similares baseado em categoria e tamanho."""
    try:
        use_case = GetSimilarChannelsUseCase(db)
        return use_case.execute(channel_id, current_user.id, limit or 10)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar canais similares: {str(e)}"
        )


@router.get("/compare")
def compare_channels(
    channel1: str = Query(..., description="ID do primeiro canal"),
    channel2: str = Query(..., description="ID do segundo canal"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compara dois canais lado a lado."""
    try:
        use_case = CompareChannelsUseCase(db)
        return use_case.execute(channel1, channel2, current_user.id)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao comparar canais: {str(e)}"
        )
