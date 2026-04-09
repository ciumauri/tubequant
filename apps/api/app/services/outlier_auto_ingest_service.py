import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.outlier import OutlierPattern
from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.use_cases.ingest_outlier import IngestOutlierUseCase

logger = logging.getLogger(__name__)


class OutlierAutoIngestService:
    """Conecta os vídeos raspados ao pipeline de ingestão determinística."""

    def __init__(self, db: Session, user_id: str):
        self.db = db
        self.user_id = user_id
        self.scraped_repo = ScrapedYouTubeRepository(db)
        self.ingest_use_case = IngestOutlierUseCase(db=db, user_id=user_id)

    def ingest_from_recent_scraped(
        self,
        *,
        limit: int = 3,
        country: Optional[str] = None,
        default_niche: str = "YouTube",
    ) -> List[dict]:
        videos = self.scraped_repo.list_recent(limit=120, country=country, sort="recent")
        if not videos:
            return []

        # Prioriza maior view_count para pegar outliers mais fortes.
        ordered = sorted(videos, key=lambda v: (v.view_count or 0), reverse=True)
        results: List[dict] = []
        for v in ordered:
            if len(results) >= limit:
                break
            url = f"https://www.youtube.com/watch?v={v.video_id}"
            existing = (
                self.db.query(OutlierPattern)
                .filter(OutlierPattern.video_id.in_([url, v.video_id]))
                .first()
            )
            if existing:
                continue
            niche_guess = (v.source or "").strip() or default_niche
            score = float(v.view_count or 0.0)
            try:
                res = self.ingest_use_case.execute(
                    video_url=url,
                    original_niche=niche_guess,
                    performance_score=score,
                )
                results.append(res)
            except Exception as exc:
                logger.warning("Falha ao ingerir vídeo raspado %s: %s", url, exc)
                continue

        return results
