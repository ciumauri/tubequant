"""Leitura/escrita do cache de inscritos por canal (TTL)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.youtube_channel_subscriber_cache import YoutubeChannelSubscriberCache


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
