"""API de thumbnails — geração de variações de prompts (Thumbnail Prompt Engine)."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.models.user import User
from app.thumbnail.domain.models import ThumbnailRequest
from app.thumbnail.application.generate_thumbnail_variations_usecase import GenerateThumbnailVariationsUseCase

router = APIRouter(prefix="/api/thumbnails", tags=["thumbnails"])


@router.post("/generate")
def generate_thumbnails(
    data: ThumbnailRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Gera múltiplas variações de prompts para thumbnail (visual hook + image prompt + text overlay).
    Cada variação pode ser usada para gerar uma imagem com Motor E (Gemini/Cloudflare) e aplicar o overlay.
    """
    usecase = GenerateThumbnailVariationsUseCase()
    thumbnails = usecase.execute(
        video_title=data.video_title,
        variations=data.variations,
        niche=data.niche,
    )
    return {
        "video_title": data.video_title,
        "thumbnails": thumbnails,
    }
