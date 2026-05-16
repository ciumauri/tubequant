"""Preenche published_at no índice discovery — scraper primeiro; API só plataforma."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.services.youtube_scraper import scrape_video_published_at_batch
from app.services.youtube_videos import fetch_video_and_channel_data
from app.utils.discovery_youtube_api_key import get_platform_youtube_api_key_for_discovery

logger = logging.getLogger(__name__)

_DEFAULT_BACKFILL_LIMIT = 500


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
    """
    1) Scrape da watch page (obrigatório, sem API key de utilizador).
    2) Opcional: Data API só com ``YOUTUBE_API_KEY`` do servidor ou BYOK do admin.
    """
    cap = max(1, min(int(limit), 2000))
    repo = YoutubeVideoDiscoveryCacheRepository(db)
    video_ids = repo.list_video_ids_missing_published_at(limit=cap)
    if not video_ids:
        return 0

    total = 0
    try:
        scraped = scrape_video_published_at_batch(video_ids, max_workers=12)
        total += _apply_published_to_rows(db, scraped)
        if total:
            db.commit()

        still_missing = repo.list_video_ids_missing_published_at(limit=cap)
        platform_key = get_platform_youtube_api_key_for_discovery(db)
        if still_missing and platform_key:
            for i in range(0, len(still_missing), 50):
                batch = still_missing[i : i + 50]
                data = fetch_video_and_channel_data(batch, platform_key)
                api_map: dict[str, datetime | None] = {}
                for vid, info in data.items():
                    api_map[vid] = info.get("published_at")
                n = _apply_published_to_rows(db, api_map)
                if n:
                    db.commit()
                total += n
    except Exception as exc:
        db.rollback()
        logger.warning("backfill_missing_published_at falhou: %s", exc)
        return total
    return total
