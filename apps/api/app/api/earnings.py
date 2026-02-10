"""
API endpoints para estimativa avançada de ganhos.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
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
    estimator = AdvancedEarningsEstimator(db)
    
    # Verificar se usuário rastreia este canal
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    
    if not any(ch.id == channel_id for ch, _ in user_channels):
        raise HTTPException(
            status_code=404, 
            detail="Canal não encontrado ou não rastreado"
        )
    
    result = estimator.estimate_channel_earnings(channel_id, period_days, country_code)
    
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
    estimator = AdvancedEarningsEstimator(db)
    benchmarks = estimator.get_cpm_benchmarks()
    
    return {
        "benchmarks": benchmarks,
        "generated_at": db.execute(text("SELECT datetime('now')")).scalar()
    }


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
    estimator = AdvancedEarningsEstimator(db)
    
    # Apenas canais do usuário
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    user_channel_ids = [ch.id for ch, _ in user_channels]
    
    if not user_channel_ids:
        return {"channels": [], "message": "Nenhum canal rastreado"}
    
    # Estimar para os canais do usuário
    results = estimator.bulk_estimate_channels(user_channel_ids, country_code)
    
    # Converter para lista e ordenar
    channel_earnings = []
    for channel_id, earnings in results.items():
        if "error" not in earnings:
            # Buscar informações do canal
            channel = next((ch for ch, _ in user_channels if ch.id == channel_id), None)
            if channel:
                channel_earnings.append({
                    "channel_id": channel_id,
                    "title": channel.title,
                    "thumbnail_url": channel.thumbnail_url,
                    "subscribers": channel.sub_count,
                    "estimated_monthly_earnings_avg": earnings["earnings_monthly"]["avg_usd"],
                    "estimated_monthly_earnings_min": earnings["earnings_monthly"]["min_usd"],
                    "estimated_monthly_earnings_max": earnings["earnings_monthly"]["max_usd"],
                    "confidence": earnings["confidence"],
                    "cpm_avg": earnings["cpm"]["avg"],
                    "cpm_range": f"${earnings['cpm']['min']}-${earnings['cpm']['max']}"
                })
    
    # Ordenar por ganhos estimados
    channel_earnings.sort(key=lambda x: x["estimated_monthly_earnings_avg"], reverse=True)
    
    return {
        "channels": channel_earnings[:limit],
        "total_channels": len(channel_earnings),
        "filters": {
            "country_code": country_code,
            "limit": limit
        }
    }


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
    # Verificar se todos os canais são rastreados pelo usuário
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    user_channel_ids = {ch.id for ch, _ in user_channels}
    
    # Validar canais
    invalid_channels = [cid for cid in channel_ids if cid not in user_channel_ids]
    if invalid_channels:
        raise HTTPException(
            status_code=400,
            detail=f"Canais não encontrados ou não rastreados: {invalid_channels}"
        )
    
    estimator = AdvancedEarningsEstimator(db)
    results = estimator.bulk_estimate_channels(channel_ids, country_code)
    
    return {
        "results": results,
        "processed_channels": len(channel_ids),
        "filters": {
            "country_code": country_code
        }
    }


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
    # Verificar se ambos os canais são rastreados
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    user_channel_ids = {ch.id for ch, _ in user_channels}
    
    if channel1_id not in user_channel_ids:
        raise HTTPException(status_code=404, detail=f"Canal {channel1_id} não encontrado")
    if channel2_id not in user_channel_ids:
        raise HTTPException(status_code=404, detail=f"Canal {channel2_id} não encontrado")
    
    estimator = AdvancedEarningsEstimator(db)
    
    # Estimar para ambos
    earnings1 = estimator.estimate_channel_earnings(channel1_id, 30, country_code)
    earnings2 = estimator.estimate_channel_earnings(channel2_id, 30, country_code)
    
    if "error" in earnings1:
        raise HTTPException(status_code=404, detail=f"Erro no canal {channel1_id}: {earnings1['error']}")
    if "error" in earnings2:
        raise HTTPException(status_code=404, detail=f"Erro no canal {channel2_id}: {earnings2['error']}")
    
    # Buscar informações dos canais
    ch1 = next((ch for ch, _ in user_channels if ch.id == channel1_id), None)
    ch2 = next((ch for ch, _ in user_channels if ch.id == channel2_id), None)
    
    def _extract_earnings_data(earnings):
        """Extrai dados de earnings de forma segura para evitar recursão."""
        return {
            "earnings_monthly": {
                "min_usd": float(earnings["earnings_monthly"]["min_usd"]),
                "max_usd": float(earnings["earnings_monthly"]["max_usd"]),
                "avg_usd": float(earnings["earnings_monthly"]["avg_usd"])
            },
            "earnings_annual": {
                "avg_usd": float(earnings["earnings_annual"]["avg_usd"])
            },
            "cpm": {
                "min": float(earnings["cpm"]["min"]),
                "max": float(earnings["cpm"]["max"]),
                "avg": float(earnings["cpm"]["avg"])
            },
            "confidence": str(earnings["confidence"])
        }

    comparison = {
        "channel1": {
            "channel_id": channel1_id,
            "title": ch1.title if ch1 else "Unknown",
            "earnings": _extract_earnings_data(earnings1)
        },
        "channel2": {
            "channel_id": channel2_id,
            "title": ch2.title if ch2 else "Unknown",
            "earnings": _extract_earnings_data(earnings2)
        },
        "winner": {
            "monthly_earnings": channel1_id if earnings1["earnings_monthly"]["avg_usd"] > earnings2["earnings_monthly"]["avg_usd"] else channel2_id,
            "cpm": channel1_id if earnings1["cpm"]["avg"] > earnings2["cpm"]["avg"] else channel2_id,
            "confidence": channel1_id if earnings1["confidence"] == "alta" and earnings2["confidence"] != "alta" else channel2_id
        },
        "difference": {
            "monthly_earnings_usd": abs(earnings1["earnings_monthly"]["avg_usd"] - earnings2["earnings_monthly"]["avg_usd"]),
            "cpm_usd": abs(earnings1["cpm"]["avg"] - earnings2["cpm"]["avg"]),
            "annual_earnings_usd": abs(earnings1["earnings_annual"]["avg_usd"] - earnings2["earnings_annual"]["avg_usd"])
        }
    }
    
    return comparison
