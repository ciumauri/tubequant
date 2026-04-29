"""API de thumbnails — ideias de thumbnail via LLM (roteiro + título)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.hybrid_llm_service import AllLLMProvidersFailedError
from app.thumbnail.domain.models import ThumbnailRequest
from app.thumbnail.application.generate_thumbnail_variations_usecase import (
    GenerateThumbnailVariationsUseCase,
)

router = APIRouter(prefix="/api/thumbnails", tags=["thumbnails"])


@router.post("/generate")
def generate_thumbnails(
    data: ThumbnailRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera N ideias (gancho + overlay + prompt) usando a **LLM BYOK** do utilizador, com base no
    roteiro (`script_sample`) e título. Requer chave ativa; sem parcial: falha = erro 503/429 como os outros fluxos LLM.
    """
    usecase = GenerateThumbnailVariationsUseCase()
    try:
        thumbnails = usecase.execute(
            db=db,
            user_id=str(current_user.id),
            video_title=data.video_title,
            variations=data.variations,
            niche=data.niche,
            language=data.language,
            script_sample=data.script_sample,
        )
    except AllLLMProvidersFailedError:
        raise
    return {
        "video_title": data.video_title,
        "thumbnails": thumbnails,
    }
