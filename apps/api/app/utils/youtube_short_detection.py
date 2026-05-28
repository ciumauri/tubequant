"""Compat: reexporta classificação de formato (preferir ``youtube_video_format``)."""

from app.utils.youtube_video_format import (  # noqa: F401
    YOUTUBE_SHORT_MAX_DURATION_SEC,
    VideoFormat,
    classify_youtube_video_format,
    is_youtube_short,
    sqlalchemy_title_looks_like_short,
    title_or_description_indicates_short,
    thumbnail_is_vertical,
)
