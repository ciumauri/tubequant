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

_broker = (settings.redis_url or "redis://localhost:6379/0").strip()

celery_app = Celery(
    "tubequant_discovery",
    broker=_broker,
)

celery_app.conf.update(
    task_track_started=True,
    task_default_queue=DISCOVERY_QUEUE,
    worker_prefetch_multiplier=1,
    # Sem result_backend o log mostra ``results: disabled`` e AsyncResult (ex. admin
    # GET /discovery/tasks/{id}/status) não vê SUCCESS/FAILURE após o worker terminar.
    result_backend=_broker,
    result_expires=86400,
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
    # published_at no índice (scraper) — necessário para filtro de período na UI.
    "discovery-backfill-published-6h": {
        "task": "tubequant.discovery.backfill_discovery_published_at",
        "schedule": crontab(minute=27, hour="*/6"),
    },
    "discovery-classify-faceless-6h": {
        "task": "tubequant.discovery.classify_discovery_faceless",
        "schedule": crontab(minute=57, hour="*/6"),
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


@celery_app.task(name="tubequant.discovery.backfill_discovery_published_at")
def backfill_discovery_published_at_task() -> dict[str, Any]:
    from app.services.discovery_cache_published_backfill import run_published_backfill_batches
    from app.services.discovery_job_log_service import append_discovery_job_log

    job_name = "backfill_discovery_published_at"
    db = SessionLocal()
    try:
        append_discovery_job_log(
            db,
            job_name=job_name,
            level="INFO",
            message="Backfill published_at: início",
            payload=None,
        )
        result = run_published_backfill_batches(db, batch_size=500, max_batches=8)
        result["ok"] = True
        lvl = "INFO"
        msg = (
            f"Backfill published_at: {result.get('updated', 0)} atualizados; "
            f"faltam {result.get('missing_end', 0)} no índice"
        )
        append_discovery_job_log(db, job_name=job_name, level=lvl, message=msg, payload=result)
        return result
    except Exception as exc:
        logger.exception("backfill_discovery_published_at_task")
        try:
            append_discovery_job_log(
                db,
                job_name=job_name,
                level="ERROR",
                message="Backfill published_at: exceção",
                payload={"error": str(exc)[:500]},
            )
        except Exception:
            pass
        return {"ok": False, "error": str(exc)}
    finally:
        db.close()


@celery_app.task(name="tubequant.discovery.classify_discovery_faceless")
def classify_discovery_faceless_task() -> dict[str, Any]:
    from app.services.discovery_faceless_classification_service import (
        DiscoveryFacelessClassificationService,
    )
    from app.services.discovery_job_log_service import append_discovery_job_log

    job_name = "classify_discovery_faceless"
    db = SessionLocal()
    try:
        append_discovery_job_log(
            db,
            job_name=job_name,
            level="INFO",
            message="Classificação faceless: início",
            payload=None,
        )
        result = DiscoveryFacelessClassificationService(db).run_batch(
            heuristic_limit=int(settings.discovery_faceless_heuristic_batch_per_run or 500),
            picoclaw_limit=int(settings.discovery_faceless_picoclaw_batch_per_run or 15),
        )
        msg = (
            f"Faceless: heurística {result.get('heuristic_videos_updated', 0)} vídeos; "
            f"PicoClaw {result.get('picoclaw_classified', 0)} canais; "
            f"pendentes {result.get('unclassified_channels_remaining', 0)} canais"
        )
        append_discovery_job_log(db, job_name=job_name, level="INFO", message=msg, payload=result)
        return result
    except Exception as exc:
        logger.exception("classify_discovery_faceless_task")
        try:
            append_discovery_job_log(
                db,
                job_name=job_name,
                level="ERROR",
                message="Classificação faceless: exceção",
                payload={"error": str(exc)[:500]},
            )
        except Exception:
            pass
        return {"ok": False, "error": str(exc)}
    finally:
        db.close()


@celery_app.task(name="tubequant.discovery.refresh_discovery_cache")
def refresh_discovery_cache_task() -> dict[str, Any]:
    from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService
    from app.services.discovery_job_log_service import append_discovery_job_log

    job_name = "refresh_discovery_cache"
    db = SessionLocal()
    try:
        append_discovery_job_log(
            db,
            job_name=job_name,
            level="INFO",
            message="Refresh discovery cache: início",
            payload=None,
        )
        key = (settings.youtube_api_key or "").strip()
        if not key or len(key) < 10:
            logger.warning("refresh_discovery_cache_task: YOUTUBE_API_KEY ausente")
            append_discovery_job_log(
                db,
                job_name=job_name,
                level="WARNING",
                message="YOUTUBE_API_KEY ausente ou inválida — refresh ignorado",
                payload={"ok": False},
            )
            return {"ok": False, "error": "youtube_api_key ausente"}

        result = DiscoveryCacheRefreshService(db).run(key)
        lvl = "ERROR" if not result.get("ok") else "INFO"
        msg = (
            "Refresh discovery cache: falhou"
            if not result.get("ok")
            else "Refresh discovery cache: concluído"
        )
        append_discovery_job_log(db, job_name=job_name, level=lvl, message=msg, payload=result)
        return result
    except Exception as exc:
        logger.exception("refresh_discovery_cache_task")
        try:
            append_discovery_job_log(
                db,
                job_name=job_name,
                level="ERROR",
                message="Refresh discovery cache: exceção",
                payload={"error": str(exc)[:500]},
            )
        except Exception:
            pass
        return {"ok": False, "error": str(exc)}
    finally:
        db.close()
