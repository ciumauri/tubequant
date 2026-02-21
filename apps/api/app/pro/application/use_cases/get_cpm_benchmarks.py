"""Use case: benchmarks de CPM por nicho e país."""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator


class GetCpmBenchmarksUseCase:
    def __init__(self, db: Session):
        self._db = db
        self._estimator = AdvancedEarningsEstimator(db)

    def execute(self) -> dict:
        benchmarks = self._estimator.get_cpm_benchmarks()
        generated_at = self._db.execute(text("SELECT datetime('now')")).scalar()
        return {"benchmarks": benchmarks, "generated_at": generated_at}
