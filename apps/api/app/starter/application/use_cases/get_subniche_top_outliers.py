from typing import List
from sqlalchemy.orm import Session
from app.schemas.starter import TopOutlierVideo, TopOutliersResponse
from app.starter.infrastructure.repositories import VideoRepository, SubnicheRepository
from app.shared.exceptions import NicheNotFoundError


class GetSubnicheTopOutliersUseCase:
    def __init__(self, db: Session):
        self._subniche_repo = SubnicheRepository(db)
        self._video_repo = VideoRepository(db)

    def execute(self, subniche_id: int, limit: int = 20, days: int = 30) -> TopOutliersResponse:
        subniche = self._subniche_repo.get_by_id(subniche_id)
        if not subniche:
            raise NicheNotFoundError("Subniche not found")
        videos = self._video_repo.get_recent_outliers(limit=limit, days=days)
        outliers = [
            TopOutlierVideo(
                id=v.id,
                title=v.title,
                channel_id=v.channel_id,
                last_vph=v.last_vph,
                total_views=v.total_views,
                published_at=v.published_at,
                thumbnail_url=v.thumbnail_url,
            )
            for v in videos
        ]
        return TopOutliersResponse(outliers=outliers, total=len(outliers))
