"""Use case: job agendado — purga + refresco métrico + baseline/Z no discovery cache."""

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService


class RunRefreshDiscoveryCacheUseCase:
    def __init__(self, db: Session):
        self._db = db

    def execute(self) -> dict:
        key = (settings.youtube_api_key or "").strip()
        return DiscoveryCacheRefreshService(self._db).run(key)
