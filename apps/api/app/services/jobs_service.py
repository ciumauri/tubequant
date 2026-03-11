"""Serviço para executar scraper e analyzer manualmente (por usuário)."""
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.services.youtube_videos import fetch_channel_videos

MAX_VIDEOS_PER_CHANNEL = 50


def compute_vph_from_metrics(metrics: list[tuple[int, object]]) -> float | None:
    """Dados os últimos 2 registros (view_count, collected_at), retorna VPH ou None."""
    if len(metrics) < 2:
        return None
    v2, t2 = metrics[0]
    v1, t1 = metrics[1]
    delta_seconds = (t2 - t1).total_seconds()
    if delta_seconds <= 0:
        return None
    hours = delta_seconds / 3600.0
    delta_views = v2 - v1
    if delta_views < 0:
        delta_views = 0
    return delta_views / hours


class JobsService:
    def __init__(self, db: Session):
        self.db = db
        self.channel_repo = ChannelRepository(db)
        self.video_repo = VideoRepository(db)

    def run_refresh_for_user(self, user_id: UUID, youtube_api_key: Optional[str] = None) -> dict:
        """
        Executa scraper + analyzer para os canais do usuário.
        youtube_api_key: opcional; se passada (ex.: da Configuração de Dados Híbridos do usuário), usa em vez da global.
        Retorna { channels_processed, videos_updated, metrics_added, outliers_set, errors }.
        """
        channel_tuples = self.channel_repo.list_by_user_id(user_id)
        if not channel_tuples:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Adicione canais no Rastreador antes de atualizar.",
            )

        channels = [c for c, _ in channel_tuples]
        channel_ids = [c.id for c in channels]

        # 1. Scraper: coleta vídeos e métricas
        channels_processed = 0
        videos_updated = 0
        metrics_added = 0
        errors = []

        for channel in channels:
            try:
                items = fetch_channel_videos(
                    channel.id, api_key=youtube_api_key, max_results=MAX_VIDEOS_PER_CHANNEL
                )
            except Exception as e:
                errors.append(f"{channel.id}: {str(e)}")
                continue

            for item in items:
                try:
                    self.video_repo.create_or_update(
                        item["id"],
                        channel.id,
                        title=item.get("title"),
                        published_at=item.get("published_at"),
                        thumbnail_url=item.get("thumbnail_url"),
                        total_views=item.get("view_count", 0),
                    )
                    self.video_repo.add_metrics_record(item["id"], item.get("view_count", 0))
                    videos_updated += 1
                    metrics_added += 1
                except Exception as e:
                    errors.append(f"video {item.get('id')}: {e}")

            if items:
                recent = items[:20]
                views = [i.get("view_count", 0) or 0 for i in recent]
                if views:
                    channel.avg_views_baseline = sum(views) / len(views)
                    self.channel_repo.update(channel)
            channels_processed += 1

        # 2. Analyzer: calcula VPH e marca outliers
        videos = self.video_repo.list_videos_with_channel_by_channel_ids(channel_ids)
        outliers_set = 0

        for video in videos:
            metrics = self.video_repo.get_recent_metrics(video.id, limit=2)
            vph = compute_vph_from_metrics(metrics)
            if vph is not None:
                video.last_vph = round(vph, 2)
            else:
                video.last_vph = None

            channel = video.channel
            avg_baseline = (channel.avg_views_baseline or 0) if channel else 0
            if avg_baseline > 0 and video.last_vph is not None:
                threshold = 3 * (avg_baseline / 24.0)
                video.is_outlier = video.last_vph > threshold
                if video.is_outlier:
                    outliers_set += 1
            else:
                video.is_outlier = False

        self.db.commit()

        return {
            "channels_processed": channels_processed,
            "videos_updated": videos_updated,
            "metrics_added": metrics_added,
            "outliers_set": outliers_set,
            "errors": errors[:10] if errors else [],
        }
