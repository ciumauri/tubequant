"""Job: purga, refresco de views (videos.list) e baseline/Z-score no índice discovery."""

from __future__ import annotations

import logging
import statistics
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import Float, and_, cast, func, or_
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
from app.services.youtube_search_live_data_api import (
    fetch_channels_country_batch,
    fetch_channels_statistics_batch,
)
from app.services.discovery_cache_published_backfill import (
    backfill_missing_published_at,
    compute_backfill_limit,
)
from app.services.youtube_videos import fetch_video_and_channel_data
from app.utils.channel_avg_views import (
    outlier_multiplier_vs_channel_avg,
    z_score_vs_channel_avg,
)
from app.utils.discovery_channel_baseline import (
    MIN_CHANNEL_VIDEOS_IN_INDEX,
    MIN_LOO_PEERS_FOR_RATIO,
    loo_baseline_from_peer_views,
    z_score_vs_peers,
)
from app.utils.discovery_content_language import resolve_content_language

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
            sub_repair = self._refresh_subscribers_across_index(key, errors)
            repair_channels = sub_repair.get("channels", []) or []
            country_n = self._refresh_channel_countries_across_index(key, errors)
            baseline_n = (
                self._recompute_baselines_and_z_scores(repair_channels, errors) if repair_channels else 0
            )
            self._db.commit()
            miss = YoutubeVideoDiscoveryCacheRepository(self._db).count_missing_published_at()
            pub_n = backfill_missing_published_at(self._db, limit=compute_backfill_limit(miss)) if miss else 0
            return {
                "ok": True,
                "purged": purged,
                "videos_refreshed": 0,
                "channels_sub_repaired": sub_repair.get("channels_repaired", 0),
                "videos_sub_updated": sub_repair.get("videos_updated", 0),
                "videos_country_updated": country_n,
                "channels_baseline_updated": baseline_n,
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
                ch_video_map: dict[str, str] = {}
                for vid in batch:
                    cid = (
                        (video_map.get(vid) or {}).get("channel_id")
                        or channel_by_video.get(vid)
                        or ""
                    ).strip()
                    if cid and vid:
                        ch_video_map[cid] = vid
                channel_max_views: dict[str, int] = {}
                for vid in batch:
                    info = video_map.get(vid) or {}
                    cid_mv = (
                        (info.get("channel_id") or channel_by_video.get(vid) or "").strip() or None
                    )
                    vc_mv = int(info.get("view_count") or 0)
                    if cid_mv and vc_mv > 0:
                        channel_max_views[cid_mv] = max(channel_max_views.get(cid_mv, 0), vc_mv)
                subs_map = self._resolve_subscriber_counts(
                    ch_ids,
                    key,
                    errors,
                    channel_video_map=ch_video_map,
                    channel_max_views=channel_max_views,
                )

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
                    if info.get("duration_seconds") is not None:
                        row.duration_seconds = int(info["duration_seconds"])
                    vf = info.get("video_format")
                    if vf in ("short", "long"):
                        row.video_format = vf
                        row.is_short = vf == "short"
                    elif info.get("is_short") is not None:
                        row.is_short = bool(info.get("is_short"))
                        row.video_format = "short" if row.is_short else "long"
                    elif row.duration_seconds and row.duration_seconds > 0:
                        from app.utils.youtube_video_format import classify_youtube_video_format

                        vf2 = classify_youtube_video_format(
                            duration_seconds=int(row.duration_seconds),
                            title=row.title,
                        )
                        row.video_format = vf2
                        row.is_short = vf2 == "short"
                    yt_sn = info.get("youtube_snippet")
                    lang_api = (info.get("default_language") or "").strip() or None
                    ch_lang: str | None = None
                    if cid:
                        cached = self._db.get(YoutubeChannelSubscriberCache, cid)
                        if cached and cached.channel_default_language:
                            ch_lang = cached.channel_default_language
                    resolved_lang = resolve_content_language(
                        api_language=lang_api,
                        title=row.title or info.get("title"),
                        snippet=yt_sn if isinstance(yt_sn, dict) else None,
                        channel_default_language=ch_lang,
                    )
                    if resolved_lang:
                        row.content_language = resolved_lang
                    row.last_metrics_refresh_at = now
                    row.updated_at = now
                    refreshed += 1

            self._db.flush()
            distinct_channels = sorted({c for c in channel_by_video.values() if c})
            sub_repair = self._refresh_subscribers_across_index(key, errors)
            repair_channels = sub_repair.get("channels", []) or []
            country_n = self._refresh_channel_countries_across_index(key, errors)
            baseline_ids = sorted(set(distinct_channels) | set(repair_channels))
            baseline_n = self._recompute_baselines_and_z_scores(baseline_ids, errors)
            lang_backfill = self.backfill_content_languages()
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
                "channels_sub_repaired": 0,
                "videos_sub_updated": 0,
                "channels_baseline_updated": 0,
                "errors": errors,
            }

        return {
            "ok": True,
            "purged": purged,
            "videos_refreshed": refreshed,
            "channels_sub_repaired": sub_repair.get("channels_repaired", 0),
            "videos_sub_updated": sub_repair.get("videos_updated", 0),
            "videos_country_updated": country_n,
            "channels_baseline_updated": baseline_n,
            "content_languages_backfilled": lang_backfill,
            "errors": errors,
        }

    def backfill_content_languages(self, *, limit: int = 10_000, recompute_all: bool = True) -> int:
        """Recalcula content_language via videos.list (idioma oficial do YouTube)."""
        from app.services.youtube_videos import fetch_video_and_channel_data

        cap = max(1, min(int(limit), 50_000))
        q = self._db.query(YoutubeVideoDiscoveryCache)
        if not recompute_all:
            q = q.filter(
                or_(
                    YoutubeVideoDiscoveryCache.content_language.is_(None),
                    YoutubeVideoDiscoveryCache.content_language == "",
                )
            )
        rows = q.limit(cap).all()
        if not rows:
            return 0
        key = (settings.youtube_api_key or "").strip()
        updated = 0
        if key and len(key) >= 10:
            for i in range(0, len(rows), 50):
                batch = rows[i : i + 50]
                vmap = fetch_video_and_channel_data([r.video_id for r in batch], key)
                for row in batch:
                    info = vmap.get(row.video_id) or {}
                    yt_sn = info.get("youtube_snippet")
                    ch_lang_bf: str | None = None
                    if row.channel_id:
                        cached_bf = self._db.get(YoutubeChannelSubscriberCache, row.channel_id)
                        if cached_bf and cached_bf.channel_default_language:
                            ch_lang_bf = cached_bf.channel_default_language
                    lang = resolve_content_language(
                        api_language=info.get("default_language"),
                        title=row.title or info.get("title"),
                        snippet=yt_sn if isinstance(yt_sn, dict) else None,
                        channel_default_language=ch_lang_bf,
                    )
                    if lang != row.content_language:
                        row.content_language = lang
                        updated += 1
            return updated
        for row in rows:
            lang = resolve_content_language(api_language=None, title=row.title)
            if lang != row.content_language:
                row.content_language = lang
                updated += 1
        return updated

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

    def _select_channels_for_subscriber_repair(self, limit: int) -> list[tuple[str, str | None]]:
        """
        Canais com vídeos antigos sem métricas ou sem inscritos.
        Retorna (channel_id, video_id amostra para scrape na watch page).
        """
        need = or_(
            YoutubeVideoDiscoveryCache.subscriber_count.is_(None),
            YoutubeVideoDiscoveryCache.last_metrics_refresh_at.is_(None),
        )
        ranked = (
            self._db.query(
                YoutubeVideoDiscoveryCache.channel_id,
                func.max(YoutubeVideoDiscoveryCache.video_id).label("sample_vid"),
                func.count().label("n"),
            )
            .filter(YoutubeVideoDiscoveryCache.channel_id.isnot(None))
            .filter(need)
            .group_by(YoutubeVideoDiscoveryCache.channel_id)
            .order_by(func.count().desc())
            .limit(max(1, limit))
            .all()
        )
        return [(str(r.channel_id), r.sample_vid) for r in ranked if r.channel_id]

    def _refresh_subscribers_across_index(
        self,
        api_key: str,
        errors: list[str],
    ) -> dict[str, Any]:
        """
        Atualiza inscritos (e ratio views/inscritos) em **todos** os vídeos de cada canal reparado.
        Cobre vídeos antigos que nunca entram no lote de 200 refrescos de views.
        """
        cap = max(
            1,
            int(getattr(settings, "discovery_cache_max_channels_sub_refresh_per_run", 300) or 300),
        )
        pairs = self._select_channels_for_subscriber_repair(cap)
        if not pairs:
            return {"channels_repaired": 0, "videos_updated": 0, "channels": []}

        videos_updated = 0
        channels_repaired = 0
        repaired_ids: list[str] = []

        for i in range(0, len(pairs), 50):
            batch = pairs[i : i + 50]
            cids = [cid for cid, _ in batch]
            ch_video_map = {cid: vid for cid, vid in batch if vid}
            views_rows = (
                self._db.query(
                    YoutubeVideoDiscoveryCache.channel_id,
                    func.max(YoutubeVideoDiscoveryCache.view_count),
                )
                .filter(YoutubeVideoDiscoveryCache.channel_id.in_(cids))
                .group_by(YoutubeVideoDiscoveryCache.channel_id)
                .all()
            )
            channel_max_views = {
                str(ch): int(mx) for ch, mx in views_rows if ch and mx is not None
            }
            subs_map = self._resolve_subscriber_counts(
                cids,
                api_key,
                errors,
                channel_video_map=ch_video_map,
                channel_max_views=channel_max_views,
            )
            for cid in cids:
                sub = subs_map.get(cid)
                if sub is None or sub <= 0:
                    continue
                ratio_expr = cast(YoutubeVideoDiscoveryCache.view_count, Float) / float(sub)
                n = (
                    self._db.query(YoutubeVideoDiscoveryCache)
                    .filter(YoutubeVideoDiscoveryCache.channel_id == cid)
                    .update(
                        {
                            YoutubeVideoDiscoveryCache.subscriber_count: int(sub),
                            YoutubeVideoDiscoveryCache.outlier_score: ratio_expr,
                        },
                        synchronize_session=False,
                    )
                )
                if n:
                    videos_updated += int(n)
                    channels_repaired += 1
                    repaired_ids.append(cid)

        return {
            "channels_repaired": channels_repaired,
            "videos_updated": videos_updated,
            "channels": repaired_ids,
        }

    def _select_channels_for_country_refresh(self, limit: int) -> list[str]:
        rows = (
            self._db.query(YoutubeVideoDiscoveryCache.channel_id)
            .filter(YoutubeVideoDiscoveryCache.channel_id.isnot(None))
            .group_by(YoutubeVideoDiscoveryCache.channel_id)
            .order_by(func.max(YoutubeVideoDiscoveryCache.updated_at).desc())
            .limit(max(1, limit))
            .all()
        )
        return [str(r[0]) for r in rows if r[0]]

    def _refresh_channel_countries_across_index(
        self,
        api_key: str,
        errors: list[str],
    ) -> int:
        """Reclassifica país pelo canal (corrige índice gravado com gl= da busca warm)."""
        cap = max(
            1,
            int(getattr(settings, "discovery_cache_max_channels_sub_refresh_per_run", 300) or 300),
        )
        channel_ids = self._select_channels_for_country_refresh(cap)
        if not channel_ids or not api_key:
            return 0

        from app.services.youtube_scraper import scrape_channel_countries_batch

        country_map: dict[str, str | None] = {}
        try:
            country_map = fetch_channels_country_batch(api_key, channel_ids)
        except Exception as exc:
            errors.append(f"channels.country refresh: {exc}")

        missing = [c for c in channel_ids if not country_map.get(c)]
        if missing:
            try:
                scraped = scrape_channel_countries_batch(missing, max_workers=4)
                for cid, cc in scraped.items():
                    if cc:
                        country_map[cid] = cc
            except Exception as exc:
                errors.append(f"scrape channel country refresh: {exc}")

        videos_updated = 0
        for cid, cc in country_map.items():
            if not cc:
                continue
            n = (
                self._db.query(YoutubeVideoDiscoveryCache)
                .filter(YoutubeVideoDiscoveryCache.channel_id == cid)
                .update({YoutubeVideoDiscoveryCache.country: cc}, synchronize_session=False)
            )
            videos_updated += int(n)
        return videos_updated

    def _resolve_subscriber_counts(
        self,
        channel_ids: list[str],
        api_key: str,
        errors: list[str],
        *,
        channel_video_map: dict[str, str] | None = None,
        channel_max_views: dict[str, int] | None = None,
    ) -> dict[str, int | None]:
        if not channel_ids:
            return {}
        uniq = list(dict.fromkeys(channel_ids))
        subs: dict[str, int | None] = {cid: None for cid in uniq}
        to_persist: dict[str, int | None] = {}

        cvmap = channel_video_map or {}
        scrape_map = {cid: cvmap[cid] for cid in uniq if cvmap.get(cid)}
        if scrape_map:
            from app.services.youtube_scraper import (
                clear_subscriber_scrape_memory_cache,
                scrape_channel_subscriber_counts,
            )

            try:
                clear_subscriber_scrape_memory_cache()
                scraped = scrape_channel_subscriber_counts(
                    scrape_map, max_workers=4, bypass_memory_cache=True
                )
                for cid, n in scraped.items():
                    if n is not None:
                        subs[cid] = n
                        to_persist[cid] = n
            except Exception as exc:
                errors.append(f"scrape inscritos: {exc}")

        from app.utils.subscriber_count_validation import (
            coalesce_subscriber_count,
            is_subscriber_count_suspicious_for_views,
        )

        scraped_raw = dict(subs)
        views_map = channel_max_views or {}
        for cid in uniq:
            if is_subscriber_count_suspicious_for_views(subs.get(cid), views_map.get(cid)):
                subs[cid] = None

        # Refresh: scrape duvidoso ou ausente → Data API (não cache BD envenenado).
        stats_to_persist: dict[str, dict[str, int | None]] = {}
        if api_key:
            try:
                need_stats = list(dict.fromkeys(uniq))
                fresh_stats = fetch_channels_statistics_batch(api_key, need_stats)
                for cid, row in fresh_stats.items():
                    merged_sub = coalesce_subscriber_count(
                        scraped=scraped_raw.get(cid),
                        api=row.get("subscriber_count"),
                        view_count=views_map.get(cid),
                    )
                    if merged_sub is not None:
                        subs[cid] = merged_sub
                    stats_to_persist[cid] = {
                        "subscriber_count": merged_sub if merged_sub is not None else row.get("subscriber_count"),
                        "channel_total_views": row.get("channel_total_views"),
                        "channel_video_count": row.get("channel_video_count"),
                        "country": row.get("country"),
                        "default_language": row.get("default_language"),
                    }
            except Exception as exc:
                errors.append(f"channels.list batch: {exc}")

        if stats_to_persist:
            try:
                YoutubeChannelSubscriberCacheRepository(self._db).upsert_statistics(
                    stats_to_persist, commit=False
                )
            except Exception as exc:
                errors.append(f"persist estatísticas canal: {exc}")
        elif to_persist:
            try:
                YoutubeChannelSubscriberCacheRepository(self._db).upsert_counts(to_persist, commit=False)
            except Exception as exc:
                errors.append(f"persist inscritos: {exc}")
        return subs

    def _recompute_baselines_and_z_scores(self, channel_ids: list[str], errors: list[str]) -> int:
        """Pontuação outlier: views ÷ média do canal (YouTube); LOO só se média indisponível."""
        now = datetime.now(timezone.utc)
        updated = 0
        avg_by_channel = YoutubeChannelSubscriberCacheRepository(self._db).get_avg_views_map(
            channel_ids
        )
        for cid in channel_ids:
            if not cid:
                continue
            try:
                vids = (
                    self._db.query(YoutubeVideoDiscoveryCache)
                    .filter(
                        YoutubeVideoDiscoveryCache.channel_id == cid,
                        YoutubeVideoDiscoveryCache.view_count.isnot(None),
                        YoutubeVideoDiscoveryCache.view_count > 0,
                    )
                    .order_by(YoutubeVideoDiscoveryCache.view_count.desc())
                    .all()
                )
                peer_views = [
                    (str(v.video_id), int(v.view_count))
                    for v in vids
                    if v.view_count is not None and int(v.view_count) > 0
                ]
                if not peer_views:
                    self._db.query(YoutubeChannelDiscoveryBaseline).filter(
                        YoutubeChannelDiscoveryBaseline.channel_id == cid
                    ).delete(synchronize_session=False)
                    self._db.query(YoutubeVideoDiscoveryCache).filter(
                        YoutubeVideoDiscoveryCache.channel_id == cid
                    ).update(
                        {
                            YoutubeVideoDiscoveryCache.outlier_z_score: None,
                            YoutubeVideoDiscoveryCache.loo_mean_views: None,
                            YoutubeVideoDiscoveryCache.performance_vs_channel: None,
                        },
                        synchronize_session=False,
                    )
                    continue

                top_vals = sorted((v for _, v in peer_views), reverse=True)[:_BASELINE_TOP_VIEWS]
                mean_v = float(sum(top_vals)) / float(len(top_vals))
                std_v: float | None
                if len(top_vals) >= 2:
                    std_v = float(statistics.pstdev(top_vals))
                    if len(top_vals) < _BASELINE_TOP_VIEWS and mean_v > 0:
                        std_v = min(std_v, mean_v * _SMALL_SAMPLE_STD_MEAN_RATIO)
                else:
                    std_v = mean_v * _SMALL_SAMPLE_STD_MEAN_RATIO if mean_v > 0 else None

                row_b = self._db.get(YoutubeChannelDiscoveryBaseline, cid)
                if row_b is None:
                    self._db.add(
                        YoutubeChannelDiscoveryBaseline(
                            channel_id=cid,
                            mean_view_count=mean_v,
                            std_view_count=std_v,
                            sample_n=len(top_vals),
                            updated_at=now,
                        )
                    )
                else:
                    row_b.mean_view_count = mean_v
                    row_b.std_view_count = std_v
                    row_b.sample_n = len(top_vals)
                    row_b.updated_at = now
                updated += 1

                channel_avg = avg_by_channel.get(cid)
                for vrow in vids:
                    vc = int(vrow.view_count) if vrow.view_count is not None else None
                    vid = str(vrow.video_id)
                    if channel_avg is not None and channel_avg > 0 and vc is not None:
                        vrow.loo_mean_views = channel_avg
                        vrow.outlier_z_score = z_score_vs_channel_avg(vc, channel_avg)
                        mult = outlier_multiplier_vs_channel_avg(vc, channel_avg)
                        vrow.performance_vs_channel = (
                            round(float(mult), 4) if mult is not None else None
                        )
                        continue
                    mean_loo, _, n_peers = loo_baseline_from_peer_views(
                        peer_views, exclude_video_id=vid, video_id=vid
                    )
                    z = z_score_vs_peers(vc, peer_views, video_id=vid)
                    ratio_ok = (
                        len(peer_views) >= MIN_CHANNEL_VIDEOS_IN_INDEX
                        and vc is not None
                        and mean_loo is not None
                        and mean_loo > 0
                        and n_peers >= MIN_LOO_PEERS_FOR_RATIO
                    )
                    vrow.loo_mean_views = mean_loo if ratio_ok else None
                    vrow.outlier_z_score = z
                    if ratio_ok:
                        vrow.performance_vs_channel = round(float(vc) / float(mean_loo), 4)
                    else:
                        vrow.performance_vs_channel = None
            except Exception as exc:
                errors.append(f"baseline {cid}: {exc}")
        return updated
