"""Use case: benchmarks de CPM por nicho e país."""
import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator

logger = logging.getLogger(__name__)


class GetCpmBenchmarksUseCase:
    def __init__(self, db: Session):
        self._db = db
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(self) -> dict:
        try:
            benchmarks = self._estimator.get_cpm_benchmarks()
        except Exception as e:
            logger.warning("Falha ao carregar benchmarks de CPM: %s", e, exc_info=True)
            benchmarks = {}
        generated_at = datetime.utcnow().isoformat()
        return {"benchmarks": benchmarks, "generated_at": generated_at}
