"""Atribui uma ideia a um dia do roadmap (9-18) ou remove a atribuição."""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.schemas.starter import VideoIdeaResponse
from app.starter.infrastructure.repositories import UserVideoIdeaRepository


class SetVideoIdeaSelectionUseCase:
    def __init__(self, db: Session):
        self._repo = UserVideoIdeaRepository(db)

    def execute(
        self, user_id: UUID, idea_id: str, selected_for_day: Optional[int]
    ) -> Optional[VideoIdeaResponse]:
        idea = self._repo.set_selected_for_day(idea_id, str(user_id), selected_for_day)
        if not idea:
            return None
        return VideoIdeaResponse(
            id=str(idea.id),
            title=idea.title,
            description=idea.description,
            niche_id=idea.niche_id,
            subniche_id=idea.subniche_id,
            selected_for_day=idea.selected_for_day,
            created_at=idea.created_at.isoformat() if idea.created_at else None,
        )
