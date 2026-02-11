"""
API endpoints para infraestrutura (proxy e TimescaleDB).
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.proxy_service import ProxyService
from app.services.timescaledb_service import TimescaleDBService
from app.core.database import get_db

router = APIRouter(prefix="/api/infrastructure", tags=["infrastructure"])


@router.get("/proxy/status")
def get_proxy_status(
    current_user: User = Depends(get_current_user),
):
    """Retorna status do serviço de proxy."""
    proxy_service = ProxyService()
    status = proxy_service.get_status()
    
    return {
        "proxy_service": status,
        "environment_variables": {
            "bright_data_configured": bool(
                current_user and (
                    ProxyService.__module__ and 
                    hasattr(ProxyService, '_initialize_providers')
                )
            ),
            "smartproxy_configured": bool(
                current_user and (
                    ProxyService.__module__ and 
                    hasattr(ProxyService, '_initialize_providers')
                )
            ),
            "custom_proxies_configured": bool(
                current_user and (
                    ProxyService.__module__ and 
                    hasattr(ProxyService, '_initialize_providers')
                )
            )
        }
    }


@router.post("/proxy/test")
def test_proxy(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
):
    """Testa todos os proxies configurados em background."""
    proxy_service = ProxyService()
    proxies = proxy_service.get_all_proxies()
    
    if not proxies:
        raise HTTPException(status_code=400, detail="Nenhum proxy configurado")
    
    def test_proxies_task():
        """Task em background para testar proxies."""
        results = []
        for proxy in proxies:
            is_working = proxy_service.test_proxy(proxy)
            results.append({
                "proxy": f"{proxy.host}:{proxy.port}",
                "working": is_working,
                "protocol": proxy.protocol
            })
        
        # Log results (em produção, salvar em banco)
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Teste de proxies concluído: {len([r for r in results if r['working']])}/{len(results)} funcionando")
    
    background_tasks.add_task(test_proxies_task)
    
    return {
        "message": "Teste de proxies iniciado em background",
        "proxies_to_test": len(proxies),
        "proxies": [f"{p.host}:{p.port}" for p in proxies]
    }


@router.post("/proxy/refresh")
def refresh_proxies(
    current_user: User = Depends(get_current_user),
):
    """Atualiza lista de proxies dos providers."""
    proxy_service = ProxyService()
    success = proxy_service.refresh_all_providers()
    
    return {
        "success": success,
        "total_proxies": len(proxy_service.get_all_proxies()),
        "message": "Proxies atualizados com sucesso" if success else "Erro ao atualizar proxies"
    }


@router.get("/timescaledb/status")
def get_timescaledb_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna status do TimescaleDB."""
    ts_service = TimescaleDBService(db)
    info = ts_service.get_database_info()
    
    return {
        "timescaledb": info,
        "environment_enabled": ts_service.enabled
    }


@router.post("/timescaledb/setup")
def setup_timescaledb(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Configura TimescaleDB (cria hypertables e continuous aggregates)."""
    ts_service = TimescaleDBService(db)
    
    if not ts_service.enabled:
        raise HTTPException(
            status_code=400, 
            detail="TimescaleDB não está habilitado. Configure ENABLE_TIMESCALEDB=true"
        )
    
    # Criar continuous aggregates
    success = ts_service.create_continuous_aggregates()
    
    return {
        "success": success,
        "message": "TimescaleDB configurado com sucesso" if success else "Erro ao configurar TimescaleDB",
        "database_info": ts_service.get_database_info()
    }


@router.get("/timescaledb/channel/{channel_id}/trends")
def get_channel_trends(
    channel_id: str,
    months: int = 6,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna análise de tendências do canal usando TimescaleDB."""
    ts_service = TimescaleDBService(db)
    
    # Verificar se usuário rastreia este canal
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    
    if not any(ch.id == channel_id for ch, _ in user_channels):
        raise HTTPException(status_code=404, detail="Canal não encontrado ou não rastreado")
    
    trends = ts_service.get_channel_growth_trends(channel_id, months)
    
    if "error" in trends:
        raise HTTPException(status_code=404, detail=trends["error"])
    
    return trends


@router.get("/timescaledb/video/{video_id}/performance")
def get_video_performance(
    video_id: str,
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna análise de performance do vídeo usando TimescaleDB."""
    ts_service = TimescaleDBService(db)
    
    # Verificar se vídeo pertence a canal rastreado
    from app.repositories.video_repository import VideoRepository
    video_repo = VideoRepository(db)
    video = video_repo.get_by_id(video_id)
    
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    
    # Verificar se usuário rastreia o canal
    from app.services.channel_service import ChannelService
    channel_service = ChannelService(db)
    user_channels = channel_service.list_by_user_id(current_user.id)
    
    if not any(ch.id == video.channel_id for ch, _ in user_channels):
        raise HTTPException(status_code=403, detail="Acesso negado ao vídeo")
    
    performance = ts_service.get_video_performance_analysis(video_id, days)
    
    if "error" in performance:
        raise HTTPException(status_code=404, detail=performance["error"])
    
    return performance


@router.get("/health")
def infrastructure_health(
    db: Session = Depends(get_db),
):
    """Health check geral da infraestrutura."""
    health_status = {
        "status": "healthy",
        "timestamp": db.execute(text("SELECT datetime('now')")).scalar(),
        "services": {}
    }
    
    # Verificar proxy service
    try:
        proxy_service = ProxyService()
        proxy_status = proxy_service.get_status()
        health_status["services"]["proxy"] = {
            "status": "healthy" if proxy_status["enabled"] else "disabled",
            "details": proxy_status
        }
    except Exception as e:
        health_status["services"]["proxy"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Verificar TimescaleDB
    try:
        ts_service = TimescaleDBService(db)
        ts_info = ts_service.get_database_info()
        health_status["services"]["timescaledb"] = {
            "status": "healthy" if ts_service.enabled else "disabled",
            "details": ts_info
        }
    except Exception as e:
        health_status["services"]["timescaledb"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Verificar banco principal
    try:
        db.execute(text("SELECT 1"))
        health_status["services"]["database"] = {
            "status": "healthy"
        }
    except Exception as e:
        health_status["services"]["database"] = {
            "status": "error",
            "error": str(e)
        }
        health_status["status"] = "unhealthy"
    
    return health_status
