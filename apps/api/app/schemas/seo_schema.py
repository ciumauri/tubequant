from pydantic import BaseModel
from typing import List, Optional

class SeoExtractionRequest(BaseModel):
    video_text: str  # Pode ser um roteiro ou transcrição bruta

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
