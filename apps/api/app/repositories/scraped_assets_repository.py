"""Leitura/escrita mínima de scraped_assets (dedupe por source + query normalizada)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.scraped_asset import ScrapedAsset


class ScrapedAssetsRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_source_and_query(self, source_id: str, query_normalized: str) -> ScrapedAsset | None:
        return (
            self._db.query(ScrapedAsset)
            .filter(
                ScrapedAsset.source_id == source_id,
                ScrapedAsset.query_normalized == query_normalized,
            )
            .one_or_none()
        )

    def upsert(
        self,
        *,
        source_id: str,
        query_normalized: str,
        public_url: str,
        source_page_url: str | None = None,
        storage_path: str | None = None,
        duration_sec: float | None = None,
    ) -> ScrapedAsset:
        row = self.get_by_source_and_query(source_id, query_normalized)
        if row is None:
            row = ScrapedAsset(
                source_id=source_id,
                query_normalized=query_normalized,
                public_url=public_url,
                source_page_url=source_page_url,
                storage_path=storage_path,
                duration_sec=duration_sec,
            )
            self._db.add(row)
        else:
            row.public_url = public_url
            row.source_page_url = source_page_url
            if storage_path is not None:
                row.storage_path = storage_path
            if duration_sec is not None:
                row.duration_sec = duration_sec
        self._db.commit()
        self._db.refresh(row)
        return row
