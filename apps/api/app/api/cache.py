from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.youtube_cache_service import YouTubeCacheService
from app.core.database import get_db

router = APIRouter(prefix="/api/cache", tags=["cache"])


@router.get("/stats")
def get_cache_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna estatísticas do cache de dados do YouTube."""
    try:
        cache_service = YouTubeCacheService(db)
        stats = cache_service.get_cache_stats()
        
        return {
            "status": "success",
            "data": stats
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar estatísticas do cache: {str(e)}"
        )


@router.post("/cleanup")
def cleanup_cache(
    max_age_days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove entradas antigas do cache."""
    try:
        cache_service = YouTubeCacheService(db)
        deleted_count = cache_service.cleanup_old_cache(max_age_days)
        
        return {
            "status": "success",
            "message": f"Limpeza concluída: {deleted_count} entradas removidas",
            "deleted_count": deleted_count
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro na limpeza de cache: {str(e)}"
        )


@router.post("/refresh/{channel_id}")
def refresh_channel_cache(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Força atualização do cache de um canal específico."""
    try:
        cache_service = YouTubeCacheService(db)
        
        # Forçar refresh dos dados
        fresh_data = cache_service.get_or_fetch_channel_data(channel_id, force_refresh=True)
        
        if not fresh_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Não foi possível obter dados do canal"
            )
        
        # Atualizar canal no banco
        updated_channel = cache_service.update_channel_from_cache(channel_id)
        
        return {
            "status": "success",
            "message": "Cache atualizado com sucesso",
            "channel_id": channel_id,
            "data_updated": updated_channel is not None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao atualizar cache: {str(e)}"
        )
