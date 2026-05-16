"""Job: purga, refresco de views (videos.list) e baseline/Z-score no índice discovery."""

from __future__ import annotations

import logging
import statistics
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.youtube_channel_discovery_baseline import YoutubeChannelDiscoveryBaseline
from app.models.youtube_channel_subscriber_cache import YoutubeChannelSubscriberCache
from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.repositories.youtube_channel_subscriber_cache_repository import (
    YoutubeChannelSubscriberCacheRepository,
)
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.services.youtube_search_live_data_api import fetch_channels_subscriber_counts_batch
from app.services.discovery_cache_published_backfill import (
    backfill_missing_published_at,
    compute_backfill_limit,
)
from app.services.youtube_videos import fetch_video_and_channel_data

logger = logging.getLogger(__name__)

# Prioridade de refresco (poupa quota): hot / médio / frio
_OUTLIER_HOT = 5.0
_OUTLIER_LOW = 1.0
_REFRESH_HOT_H = 6
_REFRESH_MID_H = 12
_REFRESH_COLD_H = 48

_BASELINE_TOP_VIEWS = 5
_MIN_STDDEV = 1e-6
# Com 2 vídeos no índice, pstdev fixa |z|≤1; teto no σ permite z>2 em cache jovem (amostra < 5).
_SMALL_SAMPLE_STD_MEAN_RATIO = 0.18


class DiscoveryCacheRefreshService:
    def __init__(self, db: Session):
        self._db = db

    def run(
        self,
        youtube_api_key: str,
        *,
        purge_days: int | None = None,
        max_video_refreshes: int | None = None,
    ) -> dict[str, Any]:
        purge_days = int(purge_days if purge_days is not None else settings.discovery_cache_purge_days)
        max_video_refreshes = int(
            max_video_refreshes if max_video_refreshes is not None else settings.discovery_cache_max_refresh_per_run
        )
        key = (youtube_api_key or "").strip()
        if not key or len(key) < 10:
            repo = YoutubeVideoDiscoveryCacheRepository(self._db)
            missing = repo.count_missing_published_at()
            pub_n = 0
            if missing > 0:
                pub_n = backfill_missing_published_at(
                    self._db, limit=compute_backfill_limit(missing)
                )
            return {
                "ok": True,
                "error": "youtube_api_key inválida ou ausente — só backfill published_at",
                "purged": 0,
                "videos_refreshed": 0,
                "channels_baseline_updated": 0,
                "published_backfill": pub_n,
                "published_at_missing": repo.count_missing_published_at(),
                "errors": [],
            }

        errors: list[str] = []
        purged = self._purge_stale(purge_days)
        rows = self._select_refresh_candidates(max_video_refreshes)
        if not rows:
            self._db.commit()
            miss = YoutubeVideoDiscoveryCacheRepository(self._db).count_missing_published_at()
            pub_n = backfill_missing_published_at(self._db, limit=compute_backfill_limit(miss)) if miss else 0
            return {
                "ok": True,
                "purged": purged,
                "videos_refreshed": 0,
                "channels_baseline_updated": 0,
                "published_backfill": pub_n,
                "errors": errors,
            }

        video_ids = [r.video_id for r in rows]
        channel_by_video = {r.video_id: (r.channel_id or "").strip() or None for r in rows}

        refreshed = 0
        try:
            for i in range(0, len(video_ids), 50):
                batch = video_ids[i : i + 50]
                video_map = fetch_video_and_channel_data(batch, key)
                ch_ids = list(
                    {
                        (video_map.get(vid) or {}).get("channel_id") or channel_by_video.get(vid)
                        for vid in batch
                    }
                )
                ch_ids = [c for c in ch_ids if c]
                subs_map = self._resolve_subscriber_counts(ch_ids, key, errors)

                now = datetime.now(timezone.utc)
                for vid in batch:
                    info = video_map.get(vid)
                    if not info:
                        continue
                    vc = int(info.get("view_count") or 0)
                    row = self._db.get(YoutubeVideoDiscoveryCache, vid)
                    if not row:
                        continue
                    cid = (info.get("channel_id") or channel_by_video.get(vid) or "").strip() or None
                    if cid and not row.channel_id:
                        row.channel_id = cid
                    sub = subs_map.get(cid) if cid else None
                    ratio = (float(vc) / float(sub)) if (sub is not None and sub > 0) else None
                    row.view_count = vc
                    if sub is not None:
                        row.subscriber_count = sub
                    row.outlier_score = ratio
                    pub = info.get("published_at")
                    if pub is not None:
                        row.published_at = pub
                    row.last_metrics_refresh_at = now
                    row.updated_at = now
                    refreshed += 1

            self._db.flush()
            distinct_channels = sorted({c for c in channel_by_video.values() if c})
            baseline_n = self._recompute_baselines_and_z_scores(distinct_channels, errors)
            self._db.commit()
            miss = YoutubeVideoDiscoveryCacheRepository(self._db).count_missing_published_at()
            if miss > 0:
                backfill_missing_published_at(self._db, limit=compute_backfill_limit(miss))
        except Exception as exc:
            self._db.rollback()
            logger.exception("discovery_cache_refresh: falha")
            errors.append(str(exc))
            return {
                "ok": False,
                "purged": purged,
                "videos_refreshed": refreshed,
                "channels_baseline_updated": 0,
                "errors": errors,
            }

        return {
            "ok": True,
            "purged": purged,
            "videos_refreshed": refreshed,
            "channels_baseline_updated": baseline_n,
            "errors": errors,
        }

    def recompute_baselines_for_channels(self, channel_ids: list[str]) -> int:
        """Recalcula baseline/Z-score para canais (sem chamar YouTube). Usado após upsert da busca live."""
        ids = sorted({(c or "").strip() for c in channel_ids if (c or "").strip()})
        if not ids:
            return 0
        errors: list[str] = []
        n = self._recompute_baselines_and_z_scores(ids, errors)
        if errors:
            for msg in errors[:5]:
                logger.warning("recompute_baselines_for_channels: %s", msg)
        self._db.commit()
        return n

    def _purge_stale(self, purge_days: int) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, purge_days))
        deleted = (
            self._db.query(YoutubeVideoDiscoveryCache)
            .filter(YoutubeVideoDiscoveryCache.updated_at < cutoff)
            .delete(synchronize_session=False)
        )
        return int(deleted)

    def _select_refresh_candidates(self, limit: int) -> list[YoutubeVideoDiscoveryCache]:
        now = datetime.now(timezone.utc)
        hot_cut = now - timedelta(hours=_REFRESH_HOT_H)
        mid_cut = now - timedelta(hours=_REFRESH_MID_H)
        cold_cut = now - timedelta(hours=_REFRESH_COLD_H)
        last_ref = YoutubeVideoDiscoveryCache.last_metrics_refresh_at

        hot = and_(
            YoutubeVideoDiscoveryCache.outlier_score.isnot(None),
            YoutubeVideoDiscoveryCache.outlier_score > _OUTLIER_HOT,
            or_(last_ref.is_(None), last_ref < hot_cut),
        )
        mid = and_(
            YoutubeVideoDiscoveryCache.outlier_score.isnot(None),
            YoutubeVideoDiscoveryCache.outlier_score >= _OUTLIER_LOW,
            YoutubeVideoDiscoveryCache.outlier_score <= _OUTLIER_HOT,
            or_(last_ref.is_(None), last_ref < mid_cut),
        )
        cold = and_(
            or_(
                YoutubeVideoDiscoveryCache.outlier_score.is_(None),
                YoutubeVideoDiscoveryCache.outlier_score < _OUTLIER_LOW,
            ),
            or_(last_ref.is_(None), last_ref < cold_cut),
        )

        return (
            self._db.query(YoutubeVideoDiscoveryCache)
            .filter(or_(hot, mid, cold))
            .order_by(
                YoutubeVideoDiscoveryCache.outlier_score.desc().nulls_last(),
                YoutubeVideoDiscoveryCache.updated_at.desc(),
            )
            .limit(limit)
            .all()
        )

    def _resolve_subscriber_counts(
        self,
        channel_ids: list[str],
        api_key: str,
        errors: list[str],
    ) -> dict[str, int | None]:
        if not channel_ids:
            return {}
        uniq = list(dict.fromkeys(channel_ids))
        subs: dict[str, int | None] = {}
        rows = (
            self._db.query(YoutubeChannelSubscriberCache)
            .filter(YoutubeChannelSubscriberCache.channel_id.in_(uniq))
            .all()
        )
        for r in rows:
            subs[r.channel_id] = int(r.subscriber_count) if r.subscriber_count is not None else None

        missing = [c for c in uniq if c not in subs]
        if not missing:
            return subs

        try:
            fresh = fetch_channels_subscriber_counts_batch(api_key, missing)
            to_persist: dict[str, int | None] = {}
            for cid in missing:
                if cid in fresh:
                    subs[cid] = fresh[cid]
                    to_persist[cid] = fresh[cid]
                elif cid not in subs:
                    subs[cid] = None
            if to_persist:
                YoutubeChannelSubscriberCacheRepository(self._db).upsert_counts(to_persist, commit=False)
        except Exception as exc:
            errors.append(f"channels.list batch: {exc}")
        return subs

    def _recompute_baselines_and_z_scores(self, channel_ids: list[str], errors: list[str]) -> int:
        """Média das top-N view_count por canal na tabela discovery; Z-score em todas as linhas do canal."""
        now = datetime.now(timezone.utc)
        updated = 0
        for cid in channel_ids:
            if not cid:
                continue
            try:
                top_views = (
                    self._db.query(YoutubeVideoDiscoveryCache.view_count)
                    .filter(
                        YoutubeVideoDiscoveryCache.channel_id == cid,
                        YoutubeVideoDiscoveryCache.view_count.isnot(None),
                        YoutubeVideoDiscoveryCache.view_count > 0,
                    )
                    .order_by(YoutubeVideoDiscoveryCache.view_count.desc())
                    .limit(_BASELINE_TOP_VIEWS)
                    .all()
                )
                vals = [int(t[0]) for t in top_views if t[0] is not None]
                if not vals:
                    self._db.query(YoutubeChannelDiscoveryBaseline).filter(
                        YoutubeChannelDiscoveryBaseline.channel_id == cid
                    ).delete(synchronize_session=False)
                    self._db.query(YoutubeVideoDiscoveryCache).filter(
                        YoutubeVideoDiscoveryCache.channel_id == cid
                    ).update({YoutubeVideoDiscoveryCache.outlier_z_score: None}, synchronize_session=False)
                    continue

                mean_v = float(sum(vals)) / float(len(vals))
                std_v: float | None
                if len(vals) >= 2:
                    std_v = float(statistics.pstdev(vals))
                    if len(vals) < _BASELINE_TOP_VIEWS and mean_v > 0:
                        std_v = min(std_v, mean_v * _SMALL_SAMPLE_STD_MEAN_RATIO)
                else:
                    std_v = None

                row_b = self._db.get(YoutubeChannelDiscoveryBaseline, cid)
                if row_b is None:
                    self._db.add(
                        YoutubeChannelDiscoveryBaseline(
                            channel_id=cid,
                            mean_view_count=mean_v,
                            std_view_count=std_v,
                            sample_n=len(vals),
                            updated_at=now,
                        )
                    )
                else:
                    row_b.mean_view_count = mean_v
                    row_b.std_view_count = std_v
                    row_b.sample_n = len(vals)
                    row_b.updated_at = now
                updated += 1

                vids = (
                    self._db.query(YoutubeVideoDiscoveryCache)
                    .filter(YoutubeVideoDiscoveryCache.channel_id == cid)
                    .all()
                )
                for vrow in vids:
                    vc = vrow.view_count
                    if vc is None or std_v is None or std_v < _MIN_STDDEV:
                        vrow.outlier_z_score = None
                    else:
                        vrow.outlier_z_score = (float(vc) - mean_v) / std_v
            except Exception as exc:
                errors.append(f"baseline {cid}: {exc}")
        return updated
