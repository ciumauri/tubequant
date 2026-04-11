"""
StockVideoService facade for stock providers (Pexels / Pixabay / Freepik).
"""

from typing import Dict, Any, List, Optional

from .stock_provider import StockVideoProvider


class StockVideoService:
    """High-level service for stock video search with cascade strategy."""

    def __init__(
        self,
        pexels_key: Optional[str] = None,
        pixabay_key: Optional[str] = None,
        freepik_key: Optional[str] = None,
    ):
        self.provider = StockVideoProvider(
            pexels_key=pexels_key,
            pixabay_key=pixabay_key,
            freepik_key=freepik_key,
        )

    def search_by_narration(
        self,
        narration: str,
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0,
        max_source_duration: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        keywords = self.provider.extract_keywords_from_text(narration)
        return self.provider.search_video_cascade(
            queries=keywords,
            orientation=orientation,
            min_width=min_width,
            min_height=min_height,
            min_duration=min_duration,
            max_source_duration=max_source_duration,
        )

    def search_by_queries(
        self,
        queries: List[str],
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0,
        max_source_duration: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        return self.provider.search_video_cascade(
            queries=queries,
            orientation=orientation,
            min_width=min_width,
            min_height=min_height,
            min_duration=min_duration,
            max_source_duration=max_source_duration,
        )
