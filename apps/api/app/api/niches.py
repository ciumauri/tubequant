"""API de nichos (explorar categorias)."""
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.niche import NicheExploreItem, NicheExploreResponse
from app.services.niche_service import NicheService
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/niches", tags=["niches"])
logger = logging.getLogger(__name__)


@router.get("/explore", response_model=NicheExploreResponse)
def explore_niches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista nichos (categorias) agregados dos canais do usuário + categorias sugeridas."""
    try:
        service = NicheService(db)
        data = service.explore(current_user.id)
        return NicheExploreResponse(
            niches=[NicheExploreItem(**n) for n in data["niches"]],
            total_hot=data["total_hot"],
            total_monitored=data["total_monitored"],
            max_growth=data["max_growth"],
        )
    except Exception as e:
        logger.exception("Erro em GET /api/niches/explore: %s", e)
        err_msg = f"{type(e).__name__}: {e}"
        raise HTTPException(status_code=500, detail=err_msg) from e
