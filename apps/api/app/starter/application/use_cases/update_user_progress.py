"""Use case: atualizar progresso do usuário em um plano."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.services.starter_service import StarterService


class UpdateUserProgressUseCase:
    """Atualiza step de progresso e retorna taxa de conclusão."""

    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self,
        user_id: UUID,
        plan_id: str,
        step: str,
        status: str,
    ) -> float:
        return self._service.update_progress(user_id, plan_id, step, status)
