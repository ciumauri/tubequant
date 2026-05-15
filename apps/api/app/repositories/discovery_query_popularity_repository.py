"""Persistência das queries mais pesquisadas (feed into job seed-discovery)."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def normalize_discovery_query(raw: str) -> str | None:
    s = " ".join((raw or "").strip().lower().split())
    if len(s) < 2:
        return None
    return s[:256]


class DiscoveryQueryPopularityRepository:
    def __init__(self, db: Session):
        self._db = db

    def record_use(self, query: str) -> None:
        n = normalize_discovery_query(query)
        if not n:
            return
        try:
            self._db.execute(
                text(
                    """
                    INSERT INTO discovery_query_popularity
                        (query_normalized, use_count, last_seen_at)
                    VALUES (:q, 1, now())
                    ON CONFLICT (query_normalized) DO UPDATE SET
                        use_count = discovery_query_popularity.use_count + 1,
                        last_seen_at = now()
                    """
                ),
                {"q": n},
            )
            self._db.commit()
        except Exception as exc:  # noqa: BLE001
            self._db.rollback()
            logger.debug("discovery_query_popularity.record_use falhou (ignorado): %s", exc)

    def top_queries(self, *, limit: int = 15) -> list[str]:
        cap = max(1, min(int(limit), 100))
        try:
            rows = self._db.execute(
                text(
                    """
                    SELECT query_normalized
                    FROM discovery_query_popularity
                    ORDER BY use_count DESC, last_seen_at DESC
                    LIMIT :lim
                    """
                ),
                {"lim": cap},
            ).fetchall()
            return [str(r[0]) for r in rows if r and r[0]]
        except Exception as exc:  # noqa: BLE001
            logger.warning("discovery_query_popularity.top_queries: %s", exc)
            return []
