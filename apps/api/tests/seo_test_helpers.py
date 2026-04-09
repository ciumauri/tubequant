"""Helpers para testes do extrator SEO (schema alinhado à API atual)."""

from typing import List, Optional

from app.schemas.seo_schema import SeoExtractionResponse

DEFAULT_METADATA = {
    "word_count": 10,
    "target_words": 1000,
    "generation_method": "test",
    "validation": {
        "word_count_ok": True,
        "outlier_position_ok": True,
        "overall_valid": True,
    },
}


def make_seo_extraction_response(
    *,
    primary_keyword: str = "digital marketing",
    viral_titles: Optional[List[str]] = None,
    youtube_description: str = "Test description",
    tags: str = "tag1, tag2, tag3",
    chapters: str = "0:00 Intro",
    hashtags: Optional[List[str]] = None,
    topic: Optional[str] = None,
    metadata: Optional[dict] = None,
    success: bool = True,
    error=None,
) -> SeoExtractionResponse:
    if viral_titles is None:
        viral_titles = ["Title 1", "Title 2", "Title 3"]
    if hashtags is None:
        hashtags = ["#tag1", "#tag2"]
    return SeoExtractionResponse(
        success=success,
        topic=topic if topic is not None else primary_keyword,
        primary_keyword=primary_keyword,
        viral_titles=viral_titles,
        youtube_description=youtube_description,
        tags=tags,
        chapters=chapters,
        hashtags=hashtags,
        metadata=metadata if metadata is not None else dict(DEFAULT_METADATA),
        error=error,
    )


def long_enough_video_text(extra: str = "") -> str:
    """Texto com >= 100 caracteres (mínimo do use case)."""
    base = (
        "In this comprehensive digital marketing guide we explore proven strategies, "
        "social media, content creation, and SEO for business growth. "
    )
    return (base + extra).strip()
