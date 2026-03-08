"""
API endpoints para TubeQuant Music — Suno Master Studio.
Geração de prompt técnico e (futuro) kit de música em batch.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.music.domain import StyleConfig
from app.music.application.use_cases import GenerateAudioPromptUseCase


router = APIRouter(prefix="/api/music", tags=["music"])


class GenerateAudioPromptRequest(BaseModel):
    """Body para gerar prompt técnico Suno v4."""
    genre_base: str = Field(..., min_length=1, description="Gênero principal (ex.: Lofi Hip Hop, Synthwave)")
    energy: int = Field(50, ge=0, le=100, description="Energia do canal, 0-100")
    nostalgia: int = Field(30, ge=0, le=100, description="Nostalgia / vibe retrô, 0-100")
    era: Optional[str] = Field(None, description="Época (ex.: 1980s Neon Synth, 2026 Modern Crisp)")
    genre_fusion: Optional[str] = Field(None, description="Segundo gênero para fusão (ex.: Trap)")
    instrumental: bool = Field(True, description="Se True, prompt para mix instrumental (no vocals)")


@router.post("/generate-audio-prompt")
def generate_audio_prompt(
    body: GenerateAudioPromptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera o prompt técnico para a API Suno v4 a partir da configuração de estilo.
    Aplica camadas de fidelidade, espacialidade (por gênero), energia/nostalgia e era.
    """
    try:
        config = StyleConfig(
            genre_base=body.genre_base,
            energy=body.energy,
            nostalgia=body.nostalgia,
            era=body.era,
            genre_fusion=body.genre_fusion,
            instrumental=body.instrumental,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    use_case = GenerateAudioPromptUseCase()
    result = use_case.execute(config)
    return result
