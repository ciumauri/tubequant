"""
API endpoints para estimativa avançada de ganhos.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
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

router = APIRouter(prefix="/api/earnings", tags=["earnings"])


@router.get("/{channel_id}/estimate")
def estimate_channel_earnings(
    channel_id: str,
    period_days: int = Query(30, ge=7, le=365, description="Período em dias"),
    country_code: Optional[str] = Query(None, description="Código do país (ISO 2)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estima ganhos de um canal com CPM granular por nicho/país.
    
    - **channel_id**: ID do canal do YouTube
    - **period_days**: Período para estimativa (default: 30 dias)
    - **country_code**: Código ISO 2 do país (ex: US, BR, UK)
    """
    use_case = EstimateChannelEarningsUseCase(db)
    result = use_case.execute(current_user.id, channel_id, period_days, country_code)
    if result is None:
        raise HTTPException(status_code=404, detail="Canal não encontrado ou não rastreado")
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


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
    try:
        return use_case.execute(current_user.id, channel_ids, country_code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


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
    result = use_case.execute(current_user.id, channel1_id, channel2_id, country_code)
    if result is None:
        raise HTTPException(status_code=404, detail="Um ou ambos os canais não encontrados")
    return result
