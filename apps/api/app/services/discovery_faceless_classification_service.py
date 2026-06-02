"""Classificação faceless persistida no índice discovery (heurística + YouTube API + LLM interno)."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.services.discovery_faceless_llm import fetch_and_classify_channel_faceless
from app.utils.discovery_video_heuristics import classify_faceless_heuristic

logger = logging.getLogger(__name__)

_CHANNEL_SAMPLE_VIDEOS = 8


class DiscoveryFacelessClassificationService:
    def __init__(self, db: Session):
        self._db = db
        self._repo = YoutubeVideoDiscoveryCacheRepository(db)

    def apply_heuristic_for_channels(self, channel_ids: list[str]) -> int:
        """Classificação síncrona na ingestão (True/False); NULL permanece ambíguo."""
        updated = 0
        for cid in channel_ids:
            cid = (cid or "").strip()
            if not cid:
                continue
            if self._repo.channel_has_faceless_set(cid):
                continue
            samples = self._repo.list_channel_sample_rows(cid, limit=_CHANNEL_SAMPLE_VIDEOS)
            if not samples:
                continue
            verdict: bool | None = None
            for row in samples:
                v = classify_faceless_heuristic(row.title, row.channel_title)
                if v is False:
                    verdict = False
                    break
                if v is True:
                    verdict = True
            if verdict is None:
                continue
            n = self._repo.set_channel_faceless(cid, verdict)
            updated += n
        if updated:
            self._db.commit()
        return updated

    def classify_channel_via_api_and_llm(self, channel_id: str) -> bool | None:
        cid = (channel_id or "").strip()
        if not cid:
            return None
        samples = self._repo.list_channel_sample_rows(cid, limit=_CHANNEL_SAMPLE_VIDEOS)
        cache_pairs = [(r.title, r.channel_title) for r in samples]
        verdict = fetch_and_classify_channel_faceless(
            self._db,
            cid,
            cache_samples=cache_pairs,
        )
        if verdict is None:
            return None
        self._repo.set_channel_faceless(cid, verdict)
        self._db.commit()
        return verdict

    def run_batch(
        self,
        *,
        heuristic_limit: int = 500,
        llm_limit: int | None = None,
    ) -> dict[str, Any]:
        """
        1) Heurística em canais pendentes (NULL).
        2) YouTube Data API + LLM interno nos canais ainda NULL (prioriza outliers).
        """
        llm_limit = int(
            llm_limit
            if llm_limit is not None
            else getattr(settings, "discovery_faceless_llm_batch_per_run", 50) or 50
        )
        pending = self._repo.list_channel_ids_pending_faceless(limit=heuristic_limit)
        heuristic_videos = self.apply_heuristic_for_channels(pending)

        llm_ok = 0
        llm_skip = 0
        if getattr(settings, "discovery_faceless_llm_enabled", True):
            for cid in self._repo.list_channel_ids_pending_faceless(
                limit=llm_limit,
                prioritize_outliers=True,
            ):
                v = self.classify_channel_via_api_and_llm(cid)
                if v is None:
                    llm_skip += 1
                else:
                    llm_ok += 1

        unclassified = self._repo.count_unclassified_faceless()
        return {
            "ok": True,
            "heuristic_videos_updated": heuristic_videos,
            "llm_classified": llm_ok,
            "llm_skipped": llm_skip,
            "unclassified_channels_remaining": unclassified,
        }


def classify_faceless_after_discovery_upsert(db: Session, channel_ids: list[str]) -> None:
    """Hook pós-upsert da busca live / warm — só heurística (rápido)."""
    if not channel_ids:
        return
    try:
        DiscoveryFacelessClassificationService(db).apply_heuristic_for_channels(channel_ids)
    except Exception as exc:
        logger.warning("faceless heuristic pós-ingestão falhou: %s", exc)
