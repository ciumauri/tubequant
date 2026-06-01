"""Leitura/escrita do cache de inscritos por canal (TTL)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.youtube_channel_subscriber_cache import YoutubeChannelSubscriberCache
from app.utils.channel_avg_views import channel_avg_views_from_statistics
from app.utils.discovery_content_language import normalize_content_language


class YoutubeChannelSubscriberCacheRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_fresh_map(
        self,
        channel_ids: list[str],
        *,
        max_age_hours: int = 48,
    ) -> dict[str, Optional[int]]:
        """
        Canais com entrada em cache ainda válida (updated_at >= agora - max_age_hours).
        Valor None significa "sabemos que não há número público" (ex.: hidden).
        Canais sem linha ou com cache expirado não aparecem no mapa.
        """
        if not channel_ids:
            return {}
        uniq = list({str(c).strip() for c in channel_ids if str(c).strip()})
        if not uniq:
            return {}
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        rows = (
            self._db.query(YoutubeChannelSubscriberCache)
            .filter(
                YoutubeChannelSubscriberCache.channel_id.in_(uniq),
                YoutubeChannelSubscriberCache.updated_at >= cutoff,
            )
            .all()
        )
        return {r.channel_id: (int(r.subscriber_count) if r.subscriber_count is not None else None) for r in rows}

    def upsert_counts(self, counts: dict[str, Optional[int]], *, commit: bool = True) -> None:
        """Grava ou atualiza contagens obtidas neste request (inclui None para hidden)."""
        if not counts:
            return
        now = datetime.now(timezone.utc)
        for cid, cnt in counts.items():
            cid = str(cid).strip()
            if not cid:
                continue
            row = (
                self._db.query(YoutubeChannelSubscriberCache)
                .filter(YoutubeChannelSubscriberCache.channel_id == cid)
                .first()
            )
            if row is None:
                self._db.add(
                    YoutubeChannelSubscriberCache(
                        channel_id=cid,
                        subscriber_count=cnt,
                        updated_at=now,
                    )
                )
            else:
                row.subscriber_count = cnt
                row.updated_at = now
        if commit:
            self._db.commit()
        else:
            self._db.flush()

    def get_avg_views_map(
        self,
        channel_ids: list[str],
        *,
        max_age_hours: int = 168,
    ) -> dict[str, float]:
        """Média viewCount/videoCount em cache (TTL). Canais sem média não entram no mapa."""
        if not channel_ids:
            return {}
        uniq = list({str(c).strip() for c in channel_ids if str(c).strip()})
        if not uniq:
            return {}
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        rows = (
            self._db.query(YoutubeChannelSubscriberCache)
            .filter(
                YoutubeChannelSubscriberCache.channel_id.in_(uniq),
                YoutubeChannelSubscriberCache.updated_at >= cutoff,
                YoutubeChannelSubscriberCache.channel_avg_views.isnot(None),
                YoutubeChannelSubscriberCache.channel_avg_views > 0,
            )
            .all()
        )
        return {r.channel_id: float(r.channel_avg_views) for r in rows}

    def upsert_statistics(
        self,
        stats: dict[str, dict[str, int | None]],
        *,
        commit: bool = True,
    ) -> None:
        """Grava inscritos + viewCount/videoCount e deriva channel_avg_views."""
        if not stats:
            return
        now = datetime.now(timezone.utc)
        for cid, row in stats.items():
            cid = str(cid).strip()
            if not cid or not isinstance(row, dict):
                continue
            subs = row.get("subscriber_count")
            total_v = row.get("channel_total_views")
            vid_n = row.get("channel_video_count")
            ch_lang = normalize_content_language(row.get("default_language"))
            avg = channel_avg_views_from_statistics(total_v, vid_n)
            existing = (
                self._db.query(YoutubeChannelSubscriberCache)
                .filter(YoutubeChannelSubscriberCache.channel_id == cid)
                .first()
            )
            if existing is None:
                self._db.add(
                    YoutubeChannelSubscriberCache(
                        channel_id=cid,
                        subscriber_count=subs,
                        channel_total_views=total_v,
                        channel_video_count=vid_n,
                        channel_avg_views=avg,
                        channel_default_language=ch_lang,
                        updated_at=now,
                    )
                )
            else:
                if subs is not None or "subscriber_count" in row:
                    existing.subscriber_count = subs
                if total_v is not None:
                    existing.channel_total_views = total_v
                if vid_n is not None:
                    existing.channel_video_count = vid_n
                if avg is not None:
                    existing.channel_avg_views = avg
                if ch_lang is not None:
                    existing.channel_default_language = ch_lang
                existing.updated_at = now
        if commit:
            self._db.commit()
        else:
            self._db.flush()
