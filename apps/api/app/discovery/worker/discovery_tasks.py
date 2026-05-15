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
    # Ingestão multi-região (domingos 05:12 UTC). Consome rede como dezenas de buscas live — ajuste ou desligue no beat.
    "discovery-warm-regions-weekly": {
        "task": "tubequant.discovery.warm_discovery_cache_regions",
        "schedule": crontab(minute=12, hour=5, day_of_week="sun"),
    },
    # Ingestão a partir das buscas mais comuns nos utilizadores (~12 em 12h, desfasado da purga/refresco).
    "discovery-seed-popular-12h": {
        "task": "tubequant.discovery.seed_discovery_popular_queries",
        "schedule": crontab(minute=42, hour="*/12"),
    },
}


@celery_app.task(name="tubequant.discovery.warm_discovery_cache_regions")
def warm_discovery_cache_regions_task() -> dict[str, Any]:
    from app.pro.application.use_cases.run_warm_discovery_cache_regions import (
        RunWarmDiscoveryCacheRegionsUseCase,
    )

    db = SessionLocal()
    try:
        return RunWarmDiscoveryCacheRegionsUseCase(db).execute()
    finally:
        db.close()


@celery_app.task(name="tubequant.discovery.seed_discovery_popular_queries")
def seed_discovery_popular_queries_task() -> dict[str, Any]:
    from app.pro.application.use_cases.run_seed_discovery_popular_queries import (
        RunSeedDiscoveryPopularQueriesUseCase,
    )

    db = SessionLocal()
    try:
        return RunSeedDiscoveryPopularQueriesUseCase(db).execute()
    finally:
        db.close()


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
