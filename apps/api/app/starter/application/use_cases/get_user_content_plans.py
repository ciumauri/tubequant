from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class GetUserContentPlansUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, user_id: UUID, limit: Optional[int] = None, offset: int = 0):
        plans, total = self._service.get_user_plans(user_id, limit=limit, offset=offset)
        return {
            "plans": plans,
            "total": total,
            "limit": limit if limit is not None else total,
            "offset": offset,
        }
