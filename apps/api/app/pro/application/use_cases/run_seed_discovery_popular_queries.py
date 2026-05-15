"""Job: ingere caches a partir das queries mais usadas no dashboard + seeds estáticas (.env)."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase
from app.repositories.discovery_query_popularity_repository import (
    DiscoveryQueryPopularityRepository,
    normalize_discovery_query,
)

logger = logging.getLogger(__name__)

# 15 mercados com grande volume — alinhados ao warmup «nicho» (~150 buscas quando ×10 queries populares).
_DEFAULT_SEED_ISOS = (
    "US",
    "DE",
    "FR",
    "GB",
    "BR",
    "JP",
    "KR",
    "IN",
    "CA",
    "AU",
    "MX",
    "ES",
    "IT",
    "NL",
    "PT",
)


def _parse_isos_csv(raw: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for part in raw.replace(";", ",").split(","):
        c = part.strip().upper()
        if len(c) != 2 or not c.isalpha():
            continue
        if c in seen:
            continue
        seen.add(c)
        out.append(c)
    return out


def _parse_queries_pipe(raw: str) -> list[str]:
    """Separador principal `|` para não ambiguar com vírgulas no termo."""
    parts = [p.strip() for p in (raw or "").split("|")]
    seen: set[str] = set()
    out: list[str] = []
    for p in parts:
        n = normalize_discovery_query(p)
        if not n or n in seen:
            continue
        seen.add(n)
        out.append(p.strip()[:200])
    return out


class RunSeedDiscoveryPopularQueriesUseCase:
    """Para cada (query × região), ``SearchVideosLiveUseCase`` sem ``recent_scan``."""

    def __init__(self, db: Session):
        self._db = db

    def execute(self) -> dict[str, Any]:
        if not settings.discovery_cache_seed_job_enabled:
            return {"ok": True, "skipped": True, "message": "DISCOVERY_CACHE_SEED_JOB_ENABLED=false"}

        pop_repo = DiscoveryQueryPopularityRepository(self._db)
        top = pop_repo.top_queries(limit=settings.discovery_cache_seed_from_popularity_limit)
        extra = _parse_queries_pipe(settings.discovery_cache_seed_queries_extra)
        queries: list[str] = []
        seen_q: set[str] = set()
        for q in top + extra:
            n = normalize_discovery_query(q)
            if not n or n in seen_q:
                continue
            seen_q.add(n)
            queries.append(q.strip()[:200])

        if not queries:
            from app.services.discovery_job_log_service import append_discovery_job_log

            append_discovery_job_log(
                self._db,
                job_name="seed_discovery_popular_queries",
                level="WARNING",
                message="Seed discovery: nenhuma query (popularidade vazia e sem extras)",
                payload={},
            )
            return {"ok": True, "calls": 0, "message": "nenhuma query popular ou extra configurada"}

        cfg_iso = (settings.discovery_cache_seed_regions or "").strip()
        isos = _parse_isos_csv(cfg_iso) if cfg_iso else list(_DEFAULT_SEED_ISOS)

        from app.services.discovery_job_log_service import append_discovery_job_log

        append_discovery_job_log(
            self._db,
            job_name="seed_discovery_popular_queries",
            level="INFO",
            message="Seed discovery: início",
            payload={
                "queries_used": len(queries),
                "regions_used": len(isos),
                "calls_expected": len(queries) * len(isos),
            },
        )

        lim = max(1, min(int(settings.discovery_cache_warm_limit_per_region), 50))
        warm_min = int(settings.discovery_cache_warm_min_views)
        min_views = warm_min if warm_min > 0 else None
        pause = float(settings.discovery_cache_warm_sleep_sec)

        uc = SearchVideosLiveUseCase(self._db)
        errors: list[str] = []
        videos_sum = 0
        calls = 0

        for q in queries:
            for iso in isos:
                calls += 1
                try:
                    res = uc.execute(
                        query=q,
                        country=iso,
                        limit=lim,
                        launch_id=None,
                        user_id=None,
                        continuation=None,
                        search_type=None,
                        min_views=min_views,
                        max_views=None,
                        date_range=None,
                        sort_by="outlier",
                        channel_size=None,
                        outliers_only=False,
                        recent_scan=False,
                        exclude_music=False,
                    )
                    videos_sum += len(res.videos) if res.videos else 0
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{iso}/{q[:32]}: {exc}")
                if pause > 0:
                    time.sleep(pause)

        result = {
            "ok": len(errors) == 0 or videos_sum > 0,
            "queries_used": len(queries),
            "regions_used": len(isos),
            "calls": calls,
            "videos_returned_live": videos_sum,
            "errors": errors[:50],
        }
        append_discovery_job_log(
            self._db,
            job_name="seed_discovery_popular_queries",
            level="INFO",
            message="Seed discovery: concluído",
            payload={
                "ok": result["ok"],
                "videos_returned_live": videos_sum,
                "calls": calls,
                "errors_sample": errors[:5],
            },
        )
        return result
