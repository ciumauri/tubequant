from pydantic import BaseModel
from typing import List

class SeoExtractionRequest(BaseModel):
    video_text: str  # Pode ser um roteiro ou transcrição bruta

class SeoExtractionResponse(BaseModel):
    primary_keyword: str
    viral_titles: List[str]
    youtube_description: str  # Padrão Wealth-Building
    tags: str
    chapters: str
    hashtags: List[str]
