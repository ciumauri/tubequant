"""API de nichos (explorar categorias)."""
from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.niche import NicheExploreItem, NicheExploreResponse
from app.services.niche_service import NicheService
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/niches", tags=["niches"])


@router.get("/explore", response_model=NicheExploreResponse)
def explore_niches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista nichos (categorias) agregados dos canais do usuário + categorias sugeridas."""
    service = NicheService(db)
    data = service.explore(current_user.id)
    return NicheExploreResponse(
        niches=[NicheExploreItem(**n) for n in data["niches"]],
        total_hot=data["total_hot"],
        total_monitored=data["total_monitored"],
        max_growth=data["max_growth"],
    )
