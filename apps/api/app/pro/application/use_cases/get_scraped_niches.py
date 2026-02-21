"""Use case: nichos principais extraídos do scraper (sem "›")."""
from sqlalchemy.orm import Session

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import ScrapedNicheItem


class GetScrapedNichesUseCase:
    def __init__(self, db: Session):
        self._repo = ScrapedYouTubeRepository(db)

    def execute(self) -> list[ScrapedNicheItem]:
        rows = self._repo.list_sources_with_counts()
        return [
            ScrapedNicheItem(source=source, video_count=count, is_subniche=False)
            for source, count in rows
            if "›" not in source
        ]
