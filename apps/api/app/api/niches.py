"""API de nichos (explorar categorias)."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.niche import NicheExploreResponse
from app.pro.application.use_cases import ExploreNichesUseCase
from app.core.database import get_db

router = APIRouter(prefix="/api/niches", tags=["niches"])
logger = logging.getLogger(__name__)


@router.get("/explore", response_model=NicheExploreResponse)
def explore_niches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista nichos (categorias) agregados dos canais do usuário + categorias sugeridas."""
    try:
        use_case = ExploreNichesUseCase(db)
        return use_case.execute(current_user.id)
    except Exception as e:
        logger.exception("Erro em GET /api/niches/explore: %s", e)
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}") from e
