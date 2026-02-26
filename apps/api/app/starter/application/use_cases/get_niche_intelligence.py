"""Retorna o pacote de inteligência do nicho (RPM, canais de exemplo, regras de otimização) para o Wizard."""
import json
from sqlalchemy.orm import Session

from app.schemas.starter import NicheIntelligenceResponse
from app.services.starter_service import StarterService
from app.shared.exceptions import NicheNotFoundError


class GetNicheIntelligenceUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, niche_id: int) -> NicheIntelligenceResponse:
        niche = self._service.niche_repo.get_by_id(niche_id)
        if not niche:
            raise NicheNotFoundError("Niche not found")

        example_channels: list = []
        if niche.example_channels:
            try:
                example_channels = json.loads(niche.example_channels)
                if not isinstance(example_channels, list):
                    example_channels = []
            except (TypeError, json.JSONDecodeError):
                example_channels = []

        optimization_rules = None
        if niche.optimization_rules:
            try:
                optimization_rules = json.loads(niche.optimization_rules)
            except (TypeError, json.JSONDecodeError):
                optimization_rules = None

        return NicheIntelligenceResponse(
            niche_id=niche.id,
            name=niche.name,
            rpm_benchmark=niche.rpm_benchmark,
            example_channels=example_channels,
            optimization_rules=optimization_rules,
        )
