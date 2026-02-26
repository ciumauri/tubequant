"""Lista ideias de vídeo do usuário."""
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.starter import VideoIdeaResponse
from app.starter.infrastructure.repositories import UserVideoIdeaRepository


class ListVideoIdeasUseCase:
    def __init__(self, db: Session):
        self._repo = UserVideoIdeaRepository(db)

    def execute(
        self,
        user_id: UUID,
        limit: int = 100,
        offset: int = 0,
        selected_only: bool = False,
    ) -> list:
        uid = str(user_id)
        rows = self._repo.list_by_user(uid, limit=limit, offset=offset, selected_only=selected_only)
        return [
            VideoIdeaResponse(
                id=str(r.id),
                title=r.title,
                description=r.description,
                niche_id=r.niche_id,
                subniche_id=r.subniche_id,
                selected_for_day=r.selected_for_day,
                created_at=r.created_at.isoformat() if r.created_at else None,
            )
            for r in rows
        ]
