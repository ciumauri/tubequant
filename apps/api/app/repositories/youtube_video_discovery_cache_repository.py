"""Escrita do índice de discovery (vídeos da busca live enriquecida)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache
from app.utils.discovery_video_heuristics import (
    _DEFAULT_RPM_USD,
    sqlalchemy_monetization_traces,
)
from app.models.youtube_video_discovery_excluded import YoutubeVideoDiscoveryExcluded
from app.schemas.dashboard import ScrapedVideoItem
from app.utils.discovery_content_language import resolve_content_language, sqlalchemy_content_language_filter
from app.utils.discovery_published_at import parse_video_published_at
from app.utils.youtube_video_format import VideoFormat, sqlalchemy_title_looks_like_short


def _views_per_subscriber_score(views: int | None, subs: int | None) -> float | None:
    if views is None or subs is None or subs <= 0:
        return None
    return float(views) / float(subs)


class YoutubeVideoDiscoveryCacheRepository:
    def __init__(self, db: Session):
        self._db = db

    def upsert_from_live_items(
        self,
        items: list[ScrapedVideoItem],
        *,
        max_rows: int = 500,
    ) -> None:
        """
        Persiste vídeos já enriquecidos (incl. subscriber_count NULL).
        outlier_score só quando views e inscritos > 0; caso contrário NULL.
        """
        if not items:
            return
        slice_items: list[ScrapedVideoItem] = list(items[:max_rows])
        candidate_ids = [(it.video_id or "").strip()[:32] for it in slice_items]
        candidate_ids = [v for v in candidate_ids if v]
        if candidate_ids:
            blocked = {
                str(r[0])
                for r in self._db.query(YoutubeVideoDiscoveryExcluded.video_id)
                .filter(YoutubeVideoDiscoveryExcluded.video_id.in_(candidate_ids))
                .all()
            }
            if blocked:
                slice_items = [it for it in slice_items if (it.video_id or "").strip() not in blocked]
        if not slice_items:
            return
        now = datetime.now(timezone.utc)
        tbl = YoutubeVideoDiscoveryCache.__table__
        rows: list[dict] = []
        for it in slice_items:
            vid = (it.video_id or "").strip()
            if not vid:
                continue
            subs = it.channel_sub_count
            views = it.view_count
            score = _views_per_subscriber_score(views, subs)
            pub_at = parse_video_published_at(
                published_at=getattr(it, "published_at", None),
                published_time_text=it.published_time_text,
            )
            ch = (it.channel_id or "").strip() or None
            ct = it.channel_title
            if ct and len(ct) > 256:
                ct = ct[:256]
            label = (it.source or "").strip()[:128] or None
            cat = (it.category_id or "").strip()[:16] or None
            vf_raw = (getattr(it, "video_format", None) or "").strip().lower()
            vf: VideoFormat = "short" if vf_raw == "short" or bool(it.is_short) else "long"
            dur = getattr(it, "duration_seconds", None)
            dur_int = int(dur) if dur is not None and int(dur) > 0 else None
            content_lang = resolve_content_language(
                api_language=getattr(it, "default_language", None),
                title=it.title,
                channel_default_language=getattr(it, "channel_default_language", None),
            ) or (getattr(it, "content_language", None) or "").strip() or None
            rows.append(
                {
                    "video_id": vid[:32],
                    "channel_id": ch[:64] if ch else None,
                    "channel_title": ct,
                    "title": it.title,
                    "thumbnail_url": (it.thumbnail_url or "")[:512] or None,
                    "view_count": int(views) if views is not None else None,
                    "subscriber_count": int(subs) if subs is not None else None,
                    "outlier_score": score,
                    "is_short": vf == "short",
                    "video_format": vf,
                    "duration_seconds": dur_int,
                    "category_id": cat,
                    "country": (it.country or "").strip()[:8] or None,
                    "content_language": content_lang,
                    "last_query_label": label,
                    "published_at": pub_at,
                    "first_seen_at": now,
                    "updated_at": now,
                }
            )
        if not rows:
            return
        stmt = pg_insert(tbl).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[tbl.c.video_id],
            set_={
                "channel_id": stmt.excluded.channel_id,
                "channel_title": stmt.excluded.channel_title,
                "title": stmt.excluded.title,
                "thumbnail_url": stmt.excluded.thumbnail_url,
                "view_count": stmt.excluded.view_count,
                "subscriber_count": stmt.excluded.subscriber_count,
                "outlier_score": stmt.excluded.outlier_score,
                "is_short": stmt.excluded.is_short,
                "video_format": stmt.excluded.video_format,
                "duration_seconds": func.coalesce(
                    stmt.excluded.duration_seconds, tbl.c.duration_seconds
                ),
                "category_id": stmt.excluded.category_id,
                # Não apagar mercado com NULL (ex.: outra fonte/scrape sem ISO)
                "country": func.coalesce(stmt.excluded.country, tbl.c.country),
                "content_language": stmt.excluded.content_language,
                "last_query_label": stmt.excluded.last_query_label,
                "published_at": func.coalesce(stmt.excluded.published_at, tbl.c.published_at),
                "updated_at": stmt.excluded.updated_at,
            },
        )
        self._db.execute(stmt)
        self._db.commit()

    def list_discovery_feed(
        self,
        *,
        min_z_score: float | None,
        published_within_days: float | None = None,
        first_seen_within_days: float | None = None,
        limit: int = 50,
        offset: int = 0,
        title_contains: str | None = None,
        subscribers_min: int | None = None,
        subscribers_max: int | None = None,
        views_min: int | None = None,
        views_max: int | None = None,
        multiplier_min: float | None = None,
        multiplier_max: float | None = None,
        performance_vs_channel_min: float | None = None,
        performance_vs_channel_max: float | None = None,
        country: str | None = None,
        shorts_only: bool | None = None,
        duration_seconds_min: int | None = None,
        duration_seconds_max: int | None = None,
        exclude_music: bool = False,
        sort_by: str = "z_score",
        monetization_only: bool = False,
        faceless_only: bool = False,
        revenue_from: float | None = None,
        revenue_to: float | None = None,
        rpm_from: float | None = None,
        rpm_to: float | None = None,
        authenticity: str | None = None,
        exclude_title_keywords: list[str] | None = None,
        include_title_keywords: list[str] | None = None,
        content_languages: list[str] | None = None,
    ) -> tuple[list[YoutubeVideoDiscoveryCache], bool]:
        """
        Leitura do índice persistido (instantâneo). Ordena por Z-score e multiplicador.
        ``min_z_score`` None ou <=0: não filtra por Z.
        ``published_within_days``: ``published_at`` >= agora − N dias (ex.: recência 6 meses).
        ``first_seen_within_days``: opcional — ``first_seen_at`` >= agora − N dias (entrou no índice).
        Retorna (linhas, has_more) usando janela limit+1.
        """
        q = self._db.query(YoutubeVideoDiscoveryCache)
        if min_z_score is not None and min_z_score > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.outlier_z_score.isnot(None),
                YoutubeVideoDiscoveryCache.outlier_z_score >= min_z_score,
            )
        if published_within_days is not None and published_within_days > 0:
            pub_cutoff = datetime.now(timezone.utc) - timedelta(days=float(published_within_days))
            q = q.filter(
                YoutubeVideoDiscoveryCache.published_at.isnot(None),
                YoutubeVideoDiscoveryCache.published_at >= pub_cutoff,
            )
        if first_seen_within_days is not None and first_seen_within_days > 0:
            seen_cutoff = datetime.now(timezone.utc) - timedelta(days=float(first_seen_within_days))
            q = q.filter(YoutubeVideoDiscoveryCache.first_seen_at >= seen_cutoff)
        needle = (title_contains or "").strip()
        if needle:
            q = q.filter(YoutubeVideoDiscoveryCache.title.ilike(f"%{needle}%"))
        if subscribers_min is not None and subscribers_min > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.subscriber_count.isnot(None),
                YoutubeVideoDiscoveryCache.subscriber_count >= subscribers_min,
            )
        if subscribers_max is not None and subscribers_max > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.subscriber_count.isnot(None),
                YoutubeVideoDiscoveryCache.subscriber_count <= subscribers_max,
            )
        if views_min is not None and views_min > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.view_count.isnot(None),
                YoutubeVideoDiscoveryCache.view_count >= views_min,
            )
        if views_max is not None and views_max > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.view_count.isnot(None),
                YoutubeVideoDiscoveryCache.view_count <= views_max,
            )
        if multiplier_min is not None and multiplier_min > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.outlier_score.isnot(None),
                YoutubeVideoDiscoveryCache.outlier_score >= multiplier_min,
            )
        if multiplier_max is not None and multiplier_max > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.outlier_score.isnot(None),
                YoutubeVideoDiscoveryCache.outlier_score <= multiplier_max,
            )
        if performance_vs_channel_min is not None and performance_vs_channel_min > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.performance_vs_channel.isnot(None),
                YoutubeVideoDiscoveryCache.performance_vs_channel >= performance_vs_channel_min,
            )
        if performance_vs_channel_max is not None and performance_vs_channel_max > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.performance_vs_channel.isnot(None),
                YoutubeVideoDiscoveryCache.performance_vs_channel <= performance_vs_channel_max,
            )
        cc = (country or "").strip().upper()
        if cc:
            q = q.filter(YoutubeVideoDiscoveryCache.country == cc)
        if shorts_only is True:
            q = q.filter(
                or_(
                    YoutubeVideoDiscoveryCache.video_format == "short",
                    YoutubeVideoDiscoveryCache.is_short.is_(True),
                    sqlalchemy_title_looks_like_short(YoutubeVideoDiscoveryCache.title),
                )
            )
        elif shorts_only is False:
            q = q.filter(
                YoutubeVideoDiscoveryCache.video_format == "long",
                YoutubeVideoDiscoveryCache.is_short.is_(False),
                ~sqlalchemy_title_looks_like_short(YoutubeVideoDiscoveryCache.title),
            )
        if duration_seconds_min is not None and duration_seconds_min > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.duration_seconds.isnot(None),
                YoutubeVideoDiscoveryCache.duration_seconds >= duration_seconds_min,
            )
        if duration_seconds_max is not None and duration_seconds_max > 0:
            q = q.filter(
                YoutubeVideoDiscoveryCache.duration_seconds.isnot(None),
                YoutubeVideoDiscoveryCache.duration_seconds <= duration_seconds_max,
            )
        if exclude_music:
            q = q.filter(
                or_(
                    YoutubeVideoDiscoveryCache.category_id.is_(None),
                    YoutubeVideoDiscoveryCache.category_id != "10",
                ),
                ~func.coalesce(YoutubeVideoDiscoveryCache.channel_title, "").ilike("% - topic%"),
            )
        if monetization_only:
            q = q.filter(sqlalchemy_monetization_traces(YoutubeVideoDiscoveryCache))
        if faceless_only:
            q = q.filter(YoutubeVideoDiscoveryCache.is_faceless.is_(True))
        tbl = YoutubeVideoDiscoveryCache
        if revenue_from is not None and revenue_from > 0:
            min_views = int(revenue_from * 1000.0 / _DEFAULT_RPM_USD)
            q = q.filter(tbl.view_count.isnot(None), tbl.view_count >= min_views)
        if revenue_to is not None and revenue_to > 0:
            max_views = int(revenue_to * 1000.0 / _DEFAULT_RPM_USD)
            q = q.filter(tbl.view_count.isnot(None), tbl.view_count <= max_views)
        if rpm_from is not None and rpm_from > 0:
            q = q.filter(tbl.view_count.isnot(None), tbl.view_count >= 5000)
        if rpm_to is not None and rpm_to > 0:
            q = q.filter(tbl.view_count.isnot(None), tbl.view_count <= 50_000_000)
        auth = (authenticity or "").strip().lower()
        if auth == "high":
            q = q.filter(tbl.outlier_z_score.isnot(None), tbl.outlier_z_score >= 2.0)
        elif auth == "general":
            q = q.filter(
                tbl.outlier_z_score.isnot(None),
                tbl.outlier_z_score >= 0.8,
                tbl.outlier_z_score < 2.0,
            )
        elif auth == "low":
            q = q.filter(or_(tbl.outlier_z_score.is_(None), tbl.outlier_z_score < 0.8))
        for kw in exclude_title_keywords or []:
            needle_ex = (kw or "").strip()
            if needle_ex:
                q = q.filter(~func.coalesce(tbl.title, "").ilike(f"%{needle_ex}%"))
        inc = [k.strip() for k in (include_title_keywords or []) if (k or "").strip()]
        if inc:
            q = q.filter(or_(*[func.coalesce(tbl.title, "").ilike(f"%{k}%") for k in inc]))
        lang_clause = sqlalchemy_content_language_filter(tbl, content_languages)
        if lang_clause is not None:
            q = q.filter(lang_clause)
        cap = max(1, min(int(limit), 100))
        off = max(0, min(int(offset), 50_000))
        sort_key = (sort_by or "z_score").strip().lower()
        if sort_key in ("views", "revenue", "rpm"):
            order_cols = [
                tbl.view_count.desc().nulls_last(),
                tbl.outlier_z_score.desc().nulls_last(),
                tbl.updated_at.desc(),
            ]
        elif sort_key == "published_at":
            order_cols = [
                tbl.published_at.desc().nulls_last(),
                tbl.outlier_z_score.desc().nulls_last(),
                tbl.updated_at.desc(),
            ]
        elif sort_key == "multiplier":
            order_cols = [
                tbl.outlier_score.desc().nulls_last(),
                tbl.outlier_z_score.desc().nulls_last(),
                tbl.updated_at.desc(),
            ]
        else:
            order_cols = [
                tbl.outlier_z_score.desc().nulls_last(),
                tbl.outlier_score.desc().nulls_last(),
                tbl.updated_at.desc(),
            ]
        batch = (
            q.order_by(*order_cols)
            .offset(off)
            .limit(cap + 1)
            .all()
        )
        has_more = len(batch) > cap
        return batch[:cap], has_more

    def set_channel_faceless(self, channel_id: str, is_faceless: bool) -> int:
        """Propaga classificação a todos os vídeos do canal no índice."""
        cid = (channel_id or "").strip()
        if not cid:
            return 0
        n = (
            self._db.query(YoutubeVideoDiscoveryCache)
            .filter(YoutubeVideoDiscoveryCache.channel_id == cid)
            .update(
                {YoutubeVideoDiscoveryCache.is_faceless: bool(is_faceless)},
                synchronize_session=False,
            )
        )
        return int(n or 0)

    def channel_has_faceless_set(self, channel_id: str) -> bool:
        """True se algum vídeo do canal já tem is_faceless não-NULL."""
        cid = (channel_id or "").strip()
        if not cid:
            return False
        row = (
            self._db.query(YoutubeVideoDiscoveryCache.video_id)
            .filter(
                YoutubeVideoDiscoveryCache.channel_id == cid,
                YoutubeVideoDiscoveryCache.is_faceless.isnot(None),
            )
            .limit(1)
            .first()
        )
        return row is not None

    def list_channel_sample_rows(
        self, channel_id: str, *, limit: int = 8
    ) -> list[YoutubeVideoDiscoveryCache]:
        cid = (channel_id or "").strip()
        if not cid:
            return []
        cap = max(1, min(int(limit), 20))
        return (
            self._db.query(YoutubeVideoDiscoveryCache)
            .filter(YoutubeVideoDiscoveryCache.channel_id == cid)
            .order_by(
                YoutubeVideoDiscoveryCache.view_count.desc().nulls_last(),
                YoutubeVideoDiscoveryCache.updated_at.desc(),
            )
            .limit(cap)
            .all()
        )

    def list_channel_ids_pending_faceless(
        self,
        *,
        limit: int = 100,
        prioritize_outliers: bool = False,
    ) -> list[str]:
        """Canais distintos com pelo menos um vídeo ``is_faceless IS NULL``."""
        cap = max(0, min(int(limit), 2000))
        if cap == 0:
            return []
        tbl = YoutubeVideoDiscoveryCache
        q = self._db.query(tbl.channel_id).filter(
            tbl.channel_id.isnot(None),
            tbl.channel_id != "",
            tbl.is_faceless.is_(None),
        )
        if prioritize_outliers:
            q = q.group_by(tbl.channel_id).order_by(
                func.max(tbl.outlier_z_score).desc().nulls_last(),
                func.max(tbl.performance_vs_channel).desc().nulls_last(),
            )
        else:
            q = q.group_by(tbl.channel_id).order_by(func.max(tbl.updated_at).desc())
        rows = q.limit(cap).all()
        return [str(r[0]).strip() for r in rows if r and r[0]]

    def count_unclassified_faceless(self) -> int:
        tbl = YoutubeVideoDiscoveryCache
        return int(
            self._db.query(func.count(func.distinct(tbl.channel_id)))
            .filter(
                tbl.channel_id.isnot(None),
                tbl.channel_id != "",
                tbl.is_faceless.is_(None),
            )
            .scalar()
            or 0
        )

    def count_faceless_unclassified_videos(self) -> int:
        tbl = YoutubeVideoDiscoveryCache
        return int(
            self._db.query(func.count())
            .select_from(tbl)
            .filter(tbl.is_faceless.is_(None))
            .scalar()
            or 0
        )

    def count_missing_published_at(self) -> int:
        tbl = YoutubeVideoDiscoveryCache
        return int(
            self._db.query(func.count())
            .select_from(tbl)
            .filter(tbl.published_at.is_(None))
            .scalar()
            or 0
        )

    def list_video_ids_missing_published_at(self, *, limit: int = 500) -> list[str]:
        """IDs no índice sem data de publicação (prioriza linhas mais recentes no cache)."""
        cap = max(1, min(int(limit), 2000))
        rows = (
            self._db.query(YoutubeVideoDiscoveryCache.video_id)
            .filter(YoutubeVideoDiscoveryCache.published_at.is_(None))
            .order_by(YoutubeVideoDiscoveryCache.updated_at.desc())
            .limit(cap)
            .all()
        )
        return [str(r[0]) for r in rows if r and r[0]]

    def count_index_by_country(self) -> tuple[int, dict[str, int]]:
        """Total de linhas no índice e contagens por ``country`` (ISO quando preenchido)."""
        tbl = YoutubeVideoDiscoveryCache
        total_q = self._db.query(func.count()).select_from(tbl)
        total = int(total_q.scalar() or 0)

        rows = (
            self._db.query(tbl.country, func.count(tbl.video_id))
            .filter(tbl.country.isnot(None))
            .filter(tbl.country != "")
            .group_by(tbl.country)
            .all()
        )
        by_country: dict[str, int] = {}
        for country, cnt in rows:
            cc = (country or "").strip().upper()
            if len(cc) < 2:
                continue
            by_country[cc] = int(cnt)
        return total, by_country

    def exclude_video_from_index(
        self,
        video_id: str,
        *,
        excluded_by_user_id: str | None = None,
    ) -> bool:
        """Remove do índice e impede re-ingestão automática (warm). Idempotente."""
        vid = (video_id or "").strip()[:32]
        if not vid:
            return False
        row = self._db.get(YoutubeVideoDiscoveryCache, vid)
        if row:
            self._db.delete(row)
        if not self._db.get(YoutubeVideoDiscoveryExcluded, vid):
            self._db.add(
                YoutubeVideoDiscoveryExcluded(
                    video_id=vid,
                    excluded_by_user_id=excluded_by_user_id,
                )
            )
        self._db.commit()
        return True

    def count_excluded(self) -> int:
        return int(self._db.query(func.count()).select_from(YoutubeVideoDiscoveryExcluded).scalar() or 0)
