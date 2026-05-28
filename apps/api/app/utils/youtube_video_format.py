"""Classificação explícita short vs long na extração YouTube (índice, busca live, outliers)."""

from __future__ import annotations

import re
from typing import Literal

VideoFormat = Literal["short", "long"]

# Short oficial YouTube (até ~3 min).
YOUTUBE_SHORT_MAX_DURATION_SEC = 180
# Vertical sem duração ou até 5 min → short-form (ex.: reel 2:15 no player normal).
VERTICAL_SHORT_FORM_MAX_DURATION_SEC = 300

_SHORTS_HASHTAG = re.compile(
    r"(?:^|[\s.,;:!?\'\"(\[\-])#\s*shorts\b|(?:^|[\s.,;:!?\'\"(\[\-])#\s*short\b",
    re.IGNORECASE | re.MULTILINE,
)


def title_or_description_indicates_short(
    title: str | None,
    description: str | None = None,
) -> bool:
    blob = f"{title or ''}\n{(description or '')[:800]}"
    if _SHORTS_HASHTAG.search(blob):
        return True
    if re.search(r"\[\s*shorts\s*\]", title or "", re.IGNORECASE):
        return True
    return False


def thumbnail_is_vertical(
    thumb_width: int | None,
    thumb_height: int | None,
) -> bool:
    if not thumb_width or not thumb_height or thumb_width <= 0 or thumb_height <= 0:
        return False
    return float(thumb_height) / float(thumb_width) >= 1.15


def classify_youtube_video_format(
    *,
    duration_seconds: int | None = None,
    title: str | None = None,
    description: str | None = None,
    scraper_short_view_count: bool = False,
    thumbnail_vertical: bool = False,
) -> VideoFormat:
    """
    Retorna label persistível: ``short`` ou ``long``.

    Ordem: sinal Short do scraper → hashtags → duração ≤3min → vertical short-form.
    """
    if scraper_short_view_count:
        return "short"
    if title_or_description_indicates_short(title, description):
        return "short"
    if duration_seconds is not None and duration_seconds > 0:
        if duration_seconds <= YOUTUBE_SHORT_MAX_DURATION_SEC:
            return "short"
        if thumbnail_vertical and duration_seconds <= VERTICAL_SHORT_FORM_MAX_DURATION_SEC:
            return "short"
        return "long"
    if thumbnail_vertical:
        return "short"
    return "long"


def is_youtube_short(**kwargs: object) -> bool:
    """Compat: True quando ``classify_youtube_video_format`` devolve ``short``."""
    return classify_youtube_video_format(**kwargs) == "short"  # type: ignore[arg-type]


def sqlalchemy_title_looks_like_short(title_column) -> object:
    from sqlalchemy import func, or_

    blob = func.coalesce(title_column, "")
    return or_(
        blob.ilike("%#shorts%"),
        blob.ilike("% #short%"),
        blob.ilike("%#short\n%"),
        blob.ilike("%[shorts]%"),
    )
