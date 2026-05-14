"""Celery: refresco e purga do youtube_video_discovery_cache.

Worker (exemplo):
  celery -A app.discovery.worker.discovery_tasks worker -l INFO -Q discovery

Beat (ex.: 12 em 12 horas, minuto 12):
  celery -A app.discovery.worker.discovery_tasks beat -l INFO
"""

from __future__ import annotations

import logging
from typing import Any

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.database import SessionLocal

logger = logging.getLogger(__name__)

DISCOVERY_QUEUE = "discovery"

celery_app = Celery(
    "tubequant_discovery",
    broker=(settings.redis_url or "redis://localhost:6379/0"),
)

celery_app.conf.update(
    task_track_started=True,
    task_default_queue=DISCOVERY_QUEUE,
    worker_prefetch_multiplier=1,
)

celery_app.conf.beat_schedule = {
    "discovery-refresh-cache-12h": {
        "task": "tubequant.discovery.refresh_discovery_cache",
        "schedule": crontab(minute=12, hour="*/12"),
    },
}


@celery_app.task(name="tubequant.discovery.refresh_discovery_cache")
def refresh_discovery_cache_task() -> dict[str, Any]:
    from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService

    key = (settings.youtube_api_key or "").strip()
    if not key or len(key) < 10:
        logger.warning("refresh_discovery_cache_task: YOUTUBE_API_KEY ausente")
        return {"ok": False, "error": "youtube_api_key ausente"}

    db = SessionLocal()
    try:
        return DiscoveryCacheRefreshService(db).run(key)
    finally:
        db.close()
