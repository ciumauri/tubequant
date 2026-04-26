from typing import List, Optional

from pydantic import BaseModel, Field


class SeoExtractionRequest(BaseModel):
    video_text: str  # Roteiro ou transcrição bruta
    video_duration_seconds: Optional[float] = Field(
        default=None,
        ge=5,
        le=7200,
        description="Duração aproximada do vídeo (s); capítulos não ultrapassam este tempo.",
    )

class SeoExtractionResponse(BaseModel):
    success: bool = True
    topic: str
    primary_keyword: str
    viral_titles: List[str]
    youtube_description: str  # Padrão Wealth-Building
    tags: str
    chapters: str
    hashtags: List[str]
    metadata: dict
    error: Optional[str] = None
