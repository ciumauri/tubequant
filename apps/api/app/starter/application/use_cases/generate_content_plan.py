from uuid import UUID
from sqlalchemy.orm import Session
from app.schemas.starter import ContentPlanGenerationRequest, ContentPlanGenerationResponse
from app.services.starter_service import StarterService
from app.shared.exceptions import NotEligibleError
from app.starter.infrastructure.repositories import UserLaunchProgressRepository
from app.starter.application.launch_roadmap_structure import PHASE_2_COMPLETE_TASK_IDS


class GenerateContentPlanUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)
        self._launch_repo = UserLaunchProgressRepository(db)

    def execute(
        self, request: ContentPlanGenerationRequest, user_id: UUID
    ) -> ContentPlanGenerationResponse:
        status_map = self._launch_repo.get_status_map(str(user_id))
        phase2_complete = all(
            status_map.get(tid) == "completed" for tid in PHASE_2_COMPLETE_TASK_IDS
        )
        if not phase2_complete:
            raise NotEligibleError(
                "Conclua a fase de nicho (Escolha + Validação) e a Configuração do Canal (dias 1-8) em Meu Lançamento "
                "para desbloquear a geração do plano de conteúdo."
            )
        return self._service.generate_content_plan(request, user_id)
