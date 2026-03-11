"""Atualiza ideias e/ou vídeos de um dia (9-18) do plano (Meu Lançamento)."""
from typing import List, Optional, Any, Dict
from uuid import UUID
from sqlalchemy.orm import Session

from app.services.starter_service import StarterService
from app.shared.exceptions import PlanNotFoundError


class UpdatePlanDayContentUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        plan_id: str,
        user_id: UUID,
        day_number: int,
        ideas: Optional[List[Dict[str, Any]]] = None,
        videos: Optional[List[Dict[str, Any]]] = None,
        modeling_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        plan = self._service.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            raise PlanNotFoundError("Content plan not found")
        result = self._service.update_plan_day_content(
            plan_id=plan_id,
            user_id=user_id,
            day_number=day_number,
            ideas=ideas,
            videos=videos,
            modeling_metadata=modeling_metadata,
        )
        if result is None:
            raise PlanNotFoundError("Day not found or invalid day number")
        return result
