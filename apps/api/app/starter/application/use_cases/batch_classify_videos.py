from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.services.starter_service import StarterService


class BatchClassifyVideosUseCase:
    def __init__(self, db: Session):
        self._service = StarterService(db)

    def execute(self, video_ids: List[str]) -> Dict[str, Tuple[Optional[int], Optional[int]]]:
        """Returns Dict[video_id, (niche_id, subniche_id)]."""
        return self._service.batch_classify_videos(video_ids)
