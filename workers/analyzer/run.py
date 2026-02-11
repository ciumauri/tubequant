#!/usr/bin/env python3
"""
Worker analyzer: calcula VPH (Views Per Hour) por vídeo e marca outliers.
Fórmula VPH: (view_count_atual - view_count_anterior) / horas_decorridas.
Outlier: last_vph > 3 × (avg_views_baseline do canal / 24).

Uso (na raiz do repositório):
  PYTHONPATH=apps/api python workers/analyzer/run.py
Requer DATABASE_URL no ambiente (ou .env).
"""
import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_API_PATH = os.path.join(_REPO_ROOT, "apps", "api")
if _API_PATH not in sys.path:
    sys.path.insert(0, _API_PATH)

from app.core.database import SessionLocal
from app.repositories.video_repository import VideoRepository


def compute_vph_from_metrics(metrics: list[tuple[int, object]]) -> float | None:
    """Dados os últimos 2 registros (view_count, collected_at) do mais recente, retorna VPH ou None."""
    if len(metrics) < 2:
        return None
    v2, t2 = metrics[0]  # mais recente
    v1, t1 = metrics[1]  # anterior
    delta_seconds = (t2 - t1).total_seconds()
    if delta_seconds <= 0:
        return None
    hours = delta_seconds / 3600.0
    delta_views = v2 - v1
    if delta_views < 0:
        delta_views = 0
    return delta_views / hours


def main():
    db = SessionLocal()
    try:
        video_repo = VideoRepository(db)
        videos = video_repo.list_videos_with_channel()
        updated = 0
        outliers_set = 0

        for video in videos:
            metrics = video_repo.get_recent_metrics(video.id, limit=2)
            vph = compute_vph_from_metrics(metrics)
            if vph is not None:
                video.last_vph = round(vph, 2)
                updated += 1
            else:
                video.last_vph = None

            # Outlier: last_vph > 3 × (avg_views_baseline / 24)
            channel = video.channel
            avg_baseline = (channel.avg_views_baseline or 0) if channel else 0
            if avg_baseline > 0 and video.last_vph is not None:
                threshold = 3 * (avg_baseline / 24.0)
                video.is_outlier = video.last_vph > threshold
                if video.is_outlier:
                    outliers_set += 1
            else:
                video.is_outlier = False

        db.commit()
        print(f"Vídeos com VPH atualizado: {updated}")
        print(f"Outliers marcados: {outliers_set}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
