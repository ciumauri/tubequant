"""
Stock Video Provider — Pexels, Pixabay e Freepik.
Ordem aleatória entre as fontes configuradas; se uma não devolver clipe, tenta as outras.
Freepik: https://docs.freepik.com/api-reference/videos/videos-api
"""

import os
import random
import re
import requests
from typing import Optional, Dict, Any, List, Iterable
import logging

logger = logging.getLogger(__name__)

FREEPIK_BASE = "https://api.freepik.com"


def _parse_freepik_duration(raw: Optional[str]) -> float:
    if not raw or not isinstance(raw, str):
        return 0.0
    parts = raw.strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
    except (TypeError, ValueError):
        return 0.0
    return 0.0


def _env_flag_true(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in ("1", "true", "yes", "on")


def _default_max_source_duration() -> float:
    raw = (os.getenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS") or "").strip()
    if raw:
        try:
            return max(3.0, float(raw))
        except ValueError:
            pass
    return 18.0


def _variant_pick_key(width: int, height: int) -> tuple[int, int]:
    """Menor tier (HD primeiro) e menos pixels — alinha com stock_broll na API."""
    max_side = max(int(width), int(height))
    if max_side <= 1920:
        tier = 0
    elif max_side <= 2560:
        tier = 1
    else:
        tier = 2
    return (tier, width * height)


def _pick_random_best_tier(candidates: List[tuple]) -> tuple:
    best = min(c[0] for c in candidates)
    tier = [c for c in candidates if c[0] == best]
    return random.choice(tier)


class StockVideoProvider:
    """URLs de vídeo stock: Pexels, Pixabay, Freepik."""

    def __init__(
        self,
        pexels_key: Optional[str] = None,
        pixabay_key: Optional[str] = None,
        freepik_key: Optional[str] = None,
    ):
        self.pexels_key = pexels_key or os.getenv("PEXELS_API_KEY")
        self.pixabay_key = pixabay_key or os.getenv("PIXABAY_API_KEY")
        self.freepik_key = freepik_key or os.getenv("FREEPIK_API_KEY")
        self._http = requests.Session()
        if _env_flag_true("STOCK_BROLL_DISABLE_FREEPIK"):
            self.freepik_key = None

        if not self.pexels_key and not self.pixabay_key and not self.freepik_key:
            raise ValueError(
                "At least one API key (Pexels, Pixabay or Freepik) must be provided"
            )

    def search_video(
        self,
        query: str,
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0,
        max_source_duration: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Search for a video using the query.
        Random order among configured providers; if one returns nothing, tries the next.
        """
        normalized_query = (query or "").strip()
        if not normalized_query:
            return None

        max_src = float(max_source_duration) if max_source_duration is not None else _default_max_source_duration()
        max_src = max(float(min_duration) + 0.01, max_src)

        steps: List[tuple[str, Any]] = []
        if self.pexels_key:
            steps.append(("pexels", self._search_pexels))
        if self.pixabay_key:
            steps.append(("pixabay", self._search_pixabay))
        if self.freepik_key:
            steps.append(("freepik", self._search_freepik))
        random.shuffle(steps)

        for name, fn in steps:
            result = fn(
                query=normalized_query,
                orientation=orientation,
                min_width=min_width,
                min_height=min_height,
                min_duration=min_duration,
                max_source_duration=max_src,
            )
            if result:
                logger.info("Found video on %s for query: %s", name, normalized_query)
                return result

        logger.warning("No video found for query: %s", normalized_query)
        return None
    
    def search_video_cascade(
        self,
        queries: Iterable[str],
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0,
        max_source_duration: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Try multiple queries in order and return the first good result."""
        for query in queries:
            result = self.search_video(
                query=query,
                orientation=orientation,
                min_width=min_width,
                min_height=min_height,
                min_duration=min_duration,
                max_source_duration=max_source_duration,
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
        min_duration: float,
        max_source_duration: float,
    ) -> Optional[Dict[str, Any]]:
        """Search Pexels API for videos"""
        if not self.pexels_key:
            return None
            
        url = f"https://api.pexels.com/videos/search"
        params = {
            "query": query,
            "per_page": 15,
            "orientation": orientation,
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
                    if video_duration < min_duration or video_duration > max_source_duration:
                        continue
                    for video_file in video_data.get('video_files', []):
                        width = int(video_file.get('width') or 0)
                        height = int(video_file.get('height') or 0)
                        if width < min_width or height < min_height:
                            continue
                        if orientation == "landscape" and width < height:
                            continue
                        key = _variant_pick_key(width, height)
                        candidates.append((key, video_data, video_file, video_duration))

                if not candidates:
                    return None

                _, best_video, best_file, best_duration = _pick_random_best_tier(candidates)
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
        min_duration: float,
        max_source_duration: float,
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
                    if duration < min_duration or duration > max_source_duration:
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
                        pick = _variant_pick_key(width, height)
                        candidates.append((pick, video_data, variant, duration))

                if not candidates:
                    return None

                _, best_video, best_variant, best_duration = _pick_random_best_tier(candidates)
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

    def _freepik_resolve_download_url(
        self,
        video_id: int,
        headers: Dict[str, str],
        *,
        min_width: int,
        min_height: int,
    ) -> tuple[Optional[str], bool]:
        """(url | None, abortar restantes ids nesta pesquisa Freepik)."""
        r = self._http.get(f"{FREEPIK_BASE}/v1/videos/{video_id}", headers=headers, timeout=30)
        if r.status_code >= 400:
            return None, False
        data = (r.json() or {}).get("data") or {}
        options = data.get("options") or []
        best: Optional[Dict[str, Any]] = None
        best_key: Optional[tuple[int, int]] = None
        for opt in options:
            if not opt.get("active", True):
                continue
            if str(opt.get("container", "")).lower() != "mp4":
                continue
            w = int(opt.get("width") or 0)
            h = int(opt.get("height") or 0)
            if w >= min_width and h >= min_height:
                key = _variant_pick_key(w, h)
                if best_key is None or key < best_key:
                    best_key = key
                    best = opt
        if not best:
            for opt in options:
                if str(opt.get("container", "")).lower() == "mp4" and opt.get("id") is not None:
                    best = opt
                    break
        if not best or best.get("id") is None:
            return None, False
        opt_id = best["id"]
        r2 = self._http.get(
            f"{FREEPIK_BASE}/v1/videos/{video_id}/options/{opt_id}/download",
            headers=headers,
            timeout=90,
        )
        if r2.status_code == 403:
            logger.debug(
                "Freepik download 403 (opção) video_id=%s — a tentar outro provedor.",
                video_id,
            )
            return None, True
        if r2.status_code < 400:
            dl = (r2.json() or {}).get("data") or {}
            url = (dl.get("url") or "").strip()
            if url:
                return url, False
        r3 = self._http.get(
            f"{FREEPIK_BASE}/v1/videos/{video_id}/download",
            headers=headers,
            timeout=90,
        )
        if r3.status_code == 403:
            logger.debug(
                "Freepik download 403 (agregado) video_id=%s — a tentar outro provedor.",
                video_id,
            )
            return None, True
        if r3.status_code >= 400:
            return None, False
        dl2 = (r3.json() or {}).get("data") or {}
        u = (dl2.get("url") or "").strip() or None
        return u, False

    def _search_freepik(
        self,
        query: str,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float,
        max_source_duration: float,
    ) -> Optional[Dict[str, Any]]:
        if not self.freepik_key:
            return None
        headers = {"x-freepik-api-key": self.freepik_key, "Accept-Language": "en-US"}
        ar = "16:9" if orientation == "landscape" else "9:16" if orientation == "portrait" else "16:9"
        params = [("term", query), ("page", "1"), ("order", "relevance"), ("filters[aspect_ratio][]", ar)]
        try:
            r = self._http.get(f"{FREEPIK_BASE}/v1/videos", headers=headers, params=params, timeout=30)
            if r.status_code >= 400:
                return None
            items = (r.json() or {}).get("data")
            if not isinstance(items, list):
                return None
            for item in items[:8]:
                vid = item.get("id")
                if vid is None:
                    continue
                dur = _parse_freepik_duration(item.get("duration"))
                if dur > 0 and dur < min_duration:
                    continue
                if dur > 0 and dur > max_source_duration:
                    continue
                url, abort_rest = self._freepik_resolve_download_url(
                    int(vid), headers, min_width=min_width, min_height=min_height
                )
                if url:
                    return {
                        "source": "freepik",
                        "url": url,
                        "id": vid,
                        "duration": dur or min_duration,
                        "width": None,
                        "height": None,
                        "fps": None,
                        "query": query,
                    }
                if abort_rest:
                    break
        except Exception as e:
            logger.error("Error searching Freepik: %s", e)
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

