"""Use case: filtros disponíveis para vídeos raspados (países e sources)."""
from sqlalchemy.orm import Session

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import ScrapedVideosFilters


class GetScrapedVideosFiltersUseCase:
    def __init__(self, db: Session):
        self._repo = ScrapedYouTubeRepository(db)

    def execute(self) -> ScrapedVideosFilters:
        return ScrapedVideosFilters(
            countries=self._repo.list_distinct_countries(),
            sources=self._repo.list_distinct_sources(),
        )
