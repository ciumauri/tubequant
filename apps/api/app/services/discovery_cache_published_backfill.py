"""Preenche published_at no índice discovery — só scraper (watch page), sem Data API."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.services.youtube_scraper import scrape_video_published_at_batch

logger = logging.getLogger(__name__)

_DEFAULT_BACKFILL_LIMIT = 500
_MAX_BACKFILL_LIMIT = 2000
# Backfill em massa: pouco paralelismo + pausa entre pedidos (evita HTTP 429 do YouTube).
_BACKFILL_SCRAPE_WORKERS = 2
_BACKFILL_SCRAPE_DELAY_SEC = 0.85


def compute_backfill_limit(missing: int, *, cap: int = _MAX_BACKFILL_LIMIT) -> int:
    """Limite adaptativo: progresso razoável por job sem bloquear o worker horas."""
    if missing <= 0:
        return 0
    return min(int(cap), max(_DEFAULT_BACKFILL_LIMIT, missing // 3))


def _apply_published_to_rows(
    db: Session,
    published_map: dict[str, datetime | None],
) -> int:
    updated = 0
    now = datetime.now(timezone.utc)
    for vid, pub in published_map.items():
        if pub is None:
            continue
        row = db.get(YoutubeVideoDiscoveryCache, vid)
        if not row:
            continue
        row.published_at = pub
        row.updated_at = now
        updated += 1
    return updated


def backfill_missing_published_at(
    db: Session,
    *,
    limit: int = _DEFAULT_BACKFILL_LIMIT,
) -> int:
    """Raspa published_at da watch page — sem BYOK de utilizador nem videos.list."""
    cap = max(1, min(int(limit), 2000))
    repo = YoutubeVideoDiscoveryCacheRepository(db)
    video_ids = repo.list_video_ids_missing_published_at(limit=cap)
    if not video_ids:
        return 0

    total = 0
    try:
        scraped = scrape_video_published_at_batch(
            video_ids,
            max_workers=_BACKFILL_SCRAPE_WORKERS,
            delay_sec=_BACKFILL_SCRAPE_DELAY_SEC,
        )
        total = _apply_published_to_rows(db, scraped)
        if total:
            db.commit()
    except Exception as exc:
        db.rollback()
        logger.warning("backfill_missing_published_at falhou: %s", exc)
        return total
    return total


def run_published_backfill_batches(
    db: Session,
    *,
    batch_size: int = 500,
    max_batches: int = 8,
) -> dict[str, int]:
    """Várias rondas só com scraper até esgotar o lote ou o índice."""
    repo = YoutubeVideoDiscoveryCacheRepository(db)
    missing_start = repo.count_missing_published_at()
    total_updated = 0
    batches = 0
    cap = max(1, min(int(batch_size), _MAX_BACKFILL_LIMIT))
    for _ in range(max(1, int(max_batches))):
        missing = repo.count_missing_published_at()
        if missing <= 0:
            break
        n = backfill_missing_published_at(db, limit=min(cap, missing))
        batches += 1
        total_updated += n
        if n <= 0:
            break
    return {
        "missing_start": missing_start,
        "missing_end": repo.count_missing_published_at(),
        "updated": total_updated,
        "batches": batches,
    }
