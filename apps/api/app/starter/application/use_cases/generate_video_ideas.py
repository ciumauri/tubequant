"""Gera 1, 2, 3... ideias de vídeo por IA e persiste no banco (uma a uma)."""
from typing import List
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.starter import VideoIdeaGenerateRequest, VideoIdeaGenerateResponse, VideoIdeaResponse
from app.services.starter_service import StarterService


class GenerateVideoIdeasUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self, request: VideoIdeaGenerateRequest, user_id: UUID
    ) -> VideoIdeaGenerateResponse:
        ideas: List[VideoIdeaResponse] = []
        metadata = None
        for _ in range(request.count):
            result = self._service.generate_one_video_idea(
                user_id=str(user_id),
                niche=request.niche,
                subniche=request.subniche,
                niche_id=request.niche_id,
                subniche_id=request.subniche_id,
                content_type="vídeo",
                language=request.language,
            )
            ideas.append(VideoIdeaResponse(**result["idea"]))
            metadata = result.get("metadata")
        return VideoIdeaGenerateResponse(ideas=ideas, metadata=metadata)
