"""
Stock Video Provider - Integration with Pexels and Pixabay APIs
Tries Pexels first (cinematic quality) then falls back to Pixabay
"""

import os
import re
import requests
from typing import Optional, Dict, Any, List, Iterable
import logging

logger = logging.getLogger(__name__)


class StockVideoProvider:
    """Provides stock video URLs from Pexels and Pixabay APIs"""
    
    def __init__(self, pexels_key: Optional[str] = None, pixabay_key: Optional[str] = None):
        self.pexels_key = pexels_key or os.getenv('PEXELS_API_KEY')
        self.pixabay_key = pixabay_key or os.getenv('PIXABAY_API_KEY')
        self._http = requests.Session()
        
        if not self.pexels_key and not self.pixabay_key:
            raise ValueError("At least one API key (Pexels or Pixabay) must be provided")
    
    def search_video(
        self,
        query: str,
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0
    ) -> Optional[Dict[str, Any]]:
        """
        Search for a video using the query.
        Tries Pexels first, then Pixabay as backup.
        
        Args:
            query: Search terms for the video
            orientation: Video orientation (landscape, portrait, square)
            
        Returns:
            Dict with source, url, and id, or None if no video found
        """
        normalized_query = (query or "").strip()
        if not normalized_query:
            return None

        # Try Pexels first (better quality, more cinematic)
        result = self._search_pexels(
            query=normalized_query,
            orientation=orientation,
            min_width=min_width,
            min_height=min_height,
            min_duration=min_duration
        )
        if result:
            logger.info(f"Found video on Pexels for query: {normalized_query}")
            return result
        
        # Fallback to Pixabay
        result = self._search_pixabay(
            query=normalized_query,
            orientation=orientation,
            min_width=min_width,
            min_height=min_height,
            min_duration=min_duration
        )
        if result:
            logger.info(f"Found video on Pixabay for query: {normalized_query}")
            return result
        
        logger.warning(f"No video found for query: {normalized_query}")
        return None
    
    def search_video_cascade(
        self,
        queries: Iterable[str],
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0
    ) -> Optional[Dict[str, Any]]:
        """Try multiple queries in order and return the first good result."""
        for query in queries:
            result = self.search_video(
                query=query,
                orientation=orientation,
                min_width=min_width,
                min_height=min_height,
                min_duration=min_duration
            )
            if result:
                return result
        return None

    def _search_pexels(
        self,
        query: str,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float
    ) -> Optional[Dict[str, Any]]:
        """Search Pexels API for videos"""
        if not self.pexels_key:
            return None
            
        url = f"https://api.pexels.com/videos/search"
        params = {
            "query": query,
            "per_page": 10,
            "orientation": orientation
        }
        headers = {"Authorization": self.pexels_key}
        
        try:
            response = self._http.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            if data.get('videos'):
                candidates = []
                for video_data in data['videos']:
                    video_duration = float(video_data.get('duration') or 0)
                    if video_duration < min_duration:
                        continue
                    for video_file in video_data.get('video_files', []):
                        width = int(video_file.get('width') or 0)
                        height = int(video_file.get('height') or 0)
                        if width < min_width or height < min_height:
                            continue
                        if orientation == "landscape" and width < height:
                            continue
                        score = self._score_candidate(width=width, height=height)
                        candidates.append(
                            (score, video_data, video_file, video_duration)
                        )

                if not candidates:
                    return None

                _, best_video, best_file, best_duration = max(candidates, key=lambda item: item[0])
                return {
                    "source": "pexels",
                    "url": best_file['link'],
                    "id": best_video['id'],
                    "duration": best_duration,
                    "width": best_file.get('width'),
                    "height": best_file.get('height'),
                    "fps": best_file.get('fps'),
                    "query": query
                }
        except Exception as e:
            logger.error(f"Error searching Pexels: {e}")
            
        return None
    
    def _search_pixabay(
        self,
        query: str,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float
    ) -> Optional[Dict[str, Any]]:
        """Search Pixabay API for videos"""
        if not self.pixabay_key:
            return None
            
        url = "https://pixabay.com/api/videos/"
        params = {
            "key": self.pixabay_key,
            "q": query,
            "per_page": 3,
            "orientation": orientation,
            "safesearch": "true"
        }
        
        try:
            response = self._http.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            if data.get('hits'):
                candidates = []
                for video_data in data['hits']:
                    duration = float(video_data.get('duration') or 0)
                    if duration < min_duration:
                        continue
                    videos = video_data.get('videos', {})
                    for key in ("large", "medium", "small", "tiny"):
                        variant = videos.get(key)
                        if not variant:
                            continue
                        width = int(variant.get('width') or 0)
                        height = int(variant.get('height') or 0)
                        if width < min_width or height < min_height:
                            continue
                        if orientation == "landscape" and width < height:
                            continue
                        score = self._score_candidate(width=width, height=height)
                        candidates.append((score, video_data, variant, duration))

                if not candidates:
                    return None

                _, best_video, best_variant, best_duration = max(candidates, key=lambda item: item[0])
                return {
                    "source": "pixabay",
                    "url": best_variant['url'],
                    "id": best_video['id'],
                    "duration": best_duration,
                    "width": best_variant.get('width'),
                    "height": best_variant.get('height'),
                    "fps": None,
                    "query": query
                }
        except Exception as e:
            logger.error(f"Error searching Pixabay: {e}")
            
        return None
    
    def extract_keywords_from_text(self, text: str) -> List[str]:
        """
        Extract relevant keywords from narration text for video search
        """
        # Simple keyword extraction - can be enhanced with NLP
        # Remove common stop words and extract meaningful terms
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'have',
            'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should',
            'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'i',
            'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them'
        }
        
        # Extract words and clean them
        words = re.findall(r'\b[a-zA-Z][\w-]+\b', text.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]

        # Build light phrase candidates to improve hit rates ("city skyline", "airplane cockpit")
        phrases = []
        for i in range(len(keywords) - 1):
            phrases.append(f"{keywords[i]} {keywords[i+1]}")

        # Keep order, deduplicate
        seen = set()
        ordered = []
        for term in keywords + phrases:
            if term not in seen:
                ordered.append(term)
                seen.add(term)

        return ordered[:8]

    @staticmethod
    def _score_candidate(width: int, height: int) -> int:
        """Favor landscape clips and higher resolutions (HD/4K first)."""
        pixels = width * height
        landscape_bonus = 300_000 if width >= height else 0
        hd_bonus = 500_000 if width >= 1280 and height >= 720 else 0
        uhd_bonus = 1_000_000 if width >= 3840 and height >= 2160 else 0
        return pixels + landscape_bonus + hd_bonus + uhd_bonus
