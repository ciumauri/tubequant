"""Use case: subnichos extraídos do scraper (com "›")."""
from sqlalchemy.orm import Session

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.schemas.dashboard import ScrapedSubnicheItem


class GetScrapedSubnichesUseCase:
    def __init__(self, db: Session):
        self._repo = ScrapedYouTubeRepository(db)

    def execute(self) -> list[ScrapedSubnicheItem]:
        rows = self._repo.list_sources_with_counts()
        result = []
        for source, count in rows:
            if "›" in source:
                parts = source.split(" › ")
                parent_niche = parts[0] if parts else source
                result.append(
                    ScrapedSubnicheItem(
                        source=source,
                        parent_niche=parent_niche,
                        video_count=count,
                    )
                )
        return result
