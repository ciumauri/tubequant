"""Retorna o pacote de inteligência do subnicho (RPM, canais de exemplo) para o Wizard."""
import json
from sqlalchemy.orm import Session

from app.schemas.starter import NicheIntelligenceResponse
from app.services.starter_service import StarterService
from app.shared.exceptions import NicheNotFoundError


class GetSubnicheIntelligenceUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, subniche_id: int) -> NicheIntelligenceResponse:
        subniche = self._service.subniche_repo.get_by_id(subniche_id)
        if not subniche:
            raise NicheNotFoundError("Subniche not found")

        example_channels: list = []
        if subniche.example_channels:
            try:
                example_channels = json.loads(subniche.example_channels)
                if not isinstance(example_channels, list):
                    example_channels = []
            except (TypeError, json.JSONDecodeError):
                example_channels = []

        return NicheIntelligenceResponse(
            niche_id=subniche.niche_id,
            name=subniche.name,
            rpm_benchmark=subniche.rpm_benchmark,
            example_channels=example_channels,
            optimization_rules=None,
        )
