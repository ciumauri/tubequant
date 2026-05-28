"""Heurísticas para inscritos raspados vs views (evita 10,6 mil no lugar de 9,26 mi)."""

from __future__ import annotations


def is_subscriber_count_suspicious_for_views(
    subscriber_count: int | None,
    view_count: int | None,
    *,
    min_views: int = 15_000,
    max_subs_when_suspicious: int = 150_000,
    min_ratio: float = 2.0,
) -> bool:
    """
    Ex.: 48K views e 10,6K inscritos → 4,5× (sidebar/parse errado em canal grande).
  """
    if subscriber_count is None or view_count is None:
        return False
    if subscriber_count <= 0 or view_count < min_views:
        return False
    if subscriber_count > max_subs_when_suspicious:
        return False
    return (view_count / subscriber_count) >= min_ratio


def coalesce_subscriber_count(
    *,
    scraped: int | None,
    api: int | None,
    view_count: int | None,
) -> int | None:
    """Prefere API quando o scrape parece inconsistente com as views do vídeo."""
    if api is not None and api > 0:
        if scraped is None or is_subscriber_count_suspicious_for_views(scraped, view_count):
            return api
    if scraped is not None and scraped > 0:
        if not is_subscriber_count_suspicious_for_views(scraped, view_count):
            return scraped
        return api if api and api > 0 else None
    return api
