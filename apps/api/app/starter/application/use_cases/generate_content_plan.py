from uuid import UUID
from sqlalchemy.orm import Session
from app.schemas.starter import ContentPlanGenerationRequest, ContentPlanGenerationResponse
from app.services.starter_service import StarterService


class GenerateContentPlanUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(
        self, request: ContentPlanGenerationRequest, user_id: UUID
    ) -> ContentPlanGenerationResponse:
        return self._service.generate_content_plan(request, user_id)
