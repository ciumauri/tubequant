from typing import Optional
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class ClearRecommendationCacheUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, pattern: Optional[str] = None) -> tuple[int, str]:
        """
        Clear recommendation cache. If pattern is None, clears all recommendation cache.
        Returns (cleared_count, message).
        """
        if pattern:
            inner = getattr(self._service.cache, "cache", None)
            cleared = inner.clear_pattern(pattern) if inner else 0
            return cleared, f"Cache cleared for pattern: {pattern}"
        cleared = self._service.cache.invalidate_recommendations_cache()
        return cleared, "All recommendation cache cleared"
