"""Repositório de vídeos para listagem e outliers."""
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.models.video import Video, MetricsHistory


class VideoRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_channel_ids(self, channel_ids: list[str], *, outliers_only: bool = False, min_vph: float | None = None):
        """Lista vídeos dos canais; se outliers_only=True, apenas is_outlier=True.
        Se min_vph fornecido, filtra apenas vídeos com last_vph >= min_vph."""
        stmt = (
            select(Video)
            .where(Video.channel_id.in_(channel_ids))
            .order_by(Video.last_vph.desc().nullslast(), Video.published_at.desc().nullslast())
        )
        if outliers_only:
            stmt = stmt.where(Video.is_outlier == True)
        if min_vph is not None:
            stmt = stmt.where(Video.last_vph >= min_vph)
        return list(self.db.scalars(stmt).all())

    def count_by_channel_ids(self, channel_ids: list[str]) -> int:
        """Total de vídeos nos canais do usuário."""
        if not channel_ids:
            return 0
        stmt = select(func.count()).select_from(Video).where(Video.channel_id.in_(channel_ids))
        return self.db.scalar(stmt) or 0

    def count_outliers_by_channel_ids(self, channel_ids: list[str]) -> int:
        """Total de vídeos outliers nos canais do usuário."""
        if not channel_ids:
            return 0
        stmt = (
            select(func.count())
            .select_from(Video)
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.is_outlier == True)
        )
        return self.db.scalar(stmt) or 0

    def avg_vph_by_channel_ids(self, channel_ids: list[str]) -> float | None:
        """Média de last_vph dos vídeos (apenas onde last_vph não é nulo)."""
        if not channel_ids:
            return None
        stmt = (
            select(func.avg(Video.last_vph))
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.last_vph.isnot(None))
        )
        val = self.db.scalar(stmt)
        return float(val) if val is not None else None

    def get_by_id(self, video_id: str) -> Video | None:
        """Retorna um vídeo pelo ID."""
        return self.db.get(Video, video_id)

    def create_or_update(
        self,
        video_id: str,
        channel_id: str,
        *,
        title: str | None = None,
        published_at=None,
        thumbnail_url: str | None = None,
        total_views: int | None = None,
    ) -> Video:
        """Cria ou atualiza um vídeo (para o worker scraper)."""
        video = self.db.get(Video, video_id)
        is_short = "#short" in (title or "").lower() or "shorts" in (title or "").lower()
        if video:
            if title is not None:
                video.title = title
                video.is_short = is_short
            if published_at is not None:
                video.published_at = published_at
            if thumbnail_url is not None:
                video.thumbnail_url = thumbnail_url
            if total_views is not None:
                video.total_views = total_views
            self.db.commit()
            self.db.refresh(video)
            return video
        video = Video(
            id=video_id,
            channel_id=channel_id,
            title=title,
            published_at=published_at,
            thumbnail_url=thumbnail_url,
            total_views=total_views or 0,
            is_short=is_short,
        )
        self.db.add(video)
        self.db.commit()
        self.db.refresh(video)
        return video

    def add_metrics_record(self, video_id: str, view_count: int) -> MetricsHistory:
        """Insere um registro em metrics_history (para o worker scraper)."""
        record = MetricsHistory(video_id=video_id, view_count=view_count)
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_recent_metrics(self, video_id: str, limit: int = 2) -> list[tuple[int, datetime]]:
        """Retorna os últimos registros de metrics_history (view_count, collected_at) ordenados do mais recente. Para cálculo de VPH."""
        stmt = (
            select(MetricsHistory.view_count, MetricsHistory.collected_at)
            .where(MetricsHistory.video_id == video_id)
            .order_by(MetricsHistory.collected_at.desc())
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [(r[0], r[1]) for r in rows]

    def list_videos_with_channel(self):
        """Lista todos os vídeos com channel carregado (para o analyzer)."""
        stmt = select(Video).options(joinedload(Video.channel)).order_by(Video.channel_id, Video.id)
        return list(self.db.scalars(stmt).unique().all())

    def list_videos_with_channel_by_channel_ids(self, channel_ids: list[str]):
        """Lista vídeos dos canais com channel carregado (para o analyzer)."""
        if not channel_ids:
            return []
        stmt = (
            select(Video)
            .options(joinedload(Video.channel))
            .where(Video.channel_id.in_(channel_ids))
            .order_by(Video.channel_id, Video.id)
        )
        return list(self.db.scalars(stmt).unique().all())
