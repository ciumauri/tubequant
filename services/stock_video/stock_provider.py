"""
Stock Video Provider — Pexels, Pixabay e Vecteezy.
Ordem aleatória entre as fontes configuradas; se uma não devolver clipe, tenta a outra.

Filtro IA (`STOCK_BROLL_AI_ONLY`, predefinição ativa): Pixabay (`content_type=ai`) e Vecteezy
(filtro no JSON; pesquisa com teto de duração alargado — clipes IA costumam ser 4K e mais longos).
Pexels não tem filtro de IA na API.
"""

import os
import random
import re
import time
from typing import Any, Dict, Iterable, List, Optional

import logging
import requests

logger = logging.getLogger(__name__)

VECTEEZY_API_BASE = "https://api.vecteezy.com"


def _default_max_source_duration() -> float:
    raw = (os.getenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS") or "").strip()
    if raw:
        try:
            return max(3.0, float(raw))
        except ValueError:
            pass
    return 18.0


def _stock_broll_ai_only() -> bool:
    v = (os.getenv("STOCK_BROLL_AI_ONLY") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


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


def _sanitize_stock_api_query(q: str) -> str:
    s = re.sub(r"\s+", " ", (q or "").strip())
    if not s:
        return s
    for ch in ("\u2018", "\u2019", "\u201c", "\u201d", "\u00ab", "\u00bb"):
        s = s.replace(ch, " ")
    s = re.sub(r"['\"`]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,.")
    return s


def _clip_query_word_boundary(s: str, max_len: int) -> str:
    if max_len < 8:
        max_len = 8
    s = (s or "").strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return (cut.strip(" ,.") or s[:max_len]).strip()


def _pixabay_api_orientation(orientation: str) -> str:
    o = (orientation or "").strip().lower()
    if o == "landscape":
        return "horizontal"
    if o == "portrait":
        return "vertical"
    if o in ("horizontal", "vertical", "all"):
        return o
    return "all"


def _vecteezy_account_id_from_env() -> Optional[int]:
    raw = (os.getenv("VECTEEZY_ACCOUNT_ID") or "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        logger.warning("VECTEEZY_ACCOUNT_ID inválido: %r", raw)
        return None


def _vecteezy_api_duration_hi_for_search(*, stock_broll_ai_only: bool, hi_from_scene: int) -> int:
    hi_from_scene = max(1, int(hi_from_scene))
    if not stock_broll_ai_only:
        return hi_from_scene
    raw = (os.getenv("STOCK_BROLL_VECTEEZY_AI_SEARCH_MAX_SECONDS") or "120").strip()
    try:
        floor = int(raw)
    except ValueError:
        floor = 120
    floor = max(30, min(floor, 600))
    return max(hi_from_scene, floor)


def _vecteezy_passes_ai_only_client_filter(res: Dict[str, Any]) -> bool:
    if not isinstance(res, dict):
        return False
    if "ai_generated" not in res:
        return True
    ag = res.get("ai_generated")
    if ag is None:
        return True
    if ag is True:
        return True
    if ag is False:
        return False
    if isinstance(ag, str):
        s = ag.strip().lower()
        if s in ("false", "0", "no"):
            return False
        if s in ("true", "1", "yes"):
            return True
        return True
    if isinstance(ag, (int, float)):
        return int(ag) != 0
    return True


def _vecteezy_pick_file_size(sizes: List[Any], min_w: int, min_h: int) -> str:
    eligible: List[tuple[int, str]] = []
    for s in sizes or []:
        if not isinstance(s, dict):
            continue
        w = int(s.get("width") or 0)
        h = int(s.get("height") or 0)
        sid = (s.get("id") or "").strip()
        if not sid:
            continue
        if w >= min_w and h >= min_h:
            eligible.append((w * h, sid))
    if eligible:
        return min(eligible, key=lambda x: x[0])[1]
    order_pref = ("small", "medium", "large", "x-large", "original", "compressed")
    ids = {(str(s.get("id") or "")).strip() for s in (sizes or []) if isinstance(s, dict)}
    for pref in order_pref:
        if pref in ids:
            return pref
    return "medium"


def _vecteezy_wait_download_url_sync(
    session: requests.Session,
    headers: Dict[str, str],
    status_url: str,
    *,
    timeout: float = 120.0,
) -> Optional[str]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = session.get(status_url, headers=headers, timeout=60.0)
        r.raise_for_status()
        body = r.json()
        url = (body.get("url") or "").strip()
        if url:
            return url
        time.sleep(1.0)
    return None


class StockVideoProvider:
    """URLs de vídeo stock: Pexels, Pixabay e Vecteezy."""

    def __init__(
        self,
        pexels_key: Optional[str] = None,
        pixabay_key: Optional[str] = None,
        vecteezy_account_id: Optional[int] = None,
        vecteezy_api_key: Optional[str] = None,
    ):
        self.pexels_key = pexels_key if pexels_key is not None else os.getenv("PEXELS_API_KEY")
        self.pixabay_key = pixabay_key if pixabay_key is not None else os.getenv("PIXABAY_API_KEY")
        self.vecteezy_account_id = (
            vecteezy_account_id
            if vecteezy_account_id is not None
            else _vecteezy_account_id_from_env()
        )
        if vecteezy_api_key is not None:
            self.vecteezy_api_key = (vecteezy_api_key or "").strip()
        else:
            self.vecteezy_api_key = (os.getenv("VECTEEZY_API_KEY") or "").strip()

        self._http = requests.Session()

        vz_ok = self.vecteezy_account_id is not None and bool(self.vecteezy_api_key)
        if not self.pexels_key and not self.pixabay_key and not vz_ok:
            raise ValueError(
                "At least one source must be configured: PEXELS_API_KEY, PIXABAY_API_KEY, "
                "or VECTEEZY_ACCOUNT_ID + VECTEEZY_API_KEY"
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
        if self.vecteezy_account_id is not None and self.vecteezy_api_key:
            steps.append(("vecteezy", self._search_vecteezy))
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
        """Search Pexels API for videos (sem filtro IA — API não suporta)."""
        if not self.pexels_key:
            return None

        url = "https://api.pexels.com/videos/search"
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
            if data.get("videos"):
                candidates = []
                for video_data in data["videos"]:
                    video_duration = float(video_data.get("duration") or 0)
                    if video_duration < min_duration or video_duration > max_source_duration:
                        continue
                    for video_file in video_data.get("video_files", []):
                        width = int(video_file.get("width") or 0)
                        height = int(video_file.get("height") or 0)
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
                    "url": best_file["link"],
                    "id": best_video["id"],
                    "duration": best_duration,
                    "width": best_file.get("width"),
                    "height": best_file.get("height"),
                    "fps": best_file.get("fps"),
                    "query": query,
                }
        except Exception as e:
            logger.error("Error searching Pexels: %s", e)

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
        """Search Pixabay API; filtro IA via content_type=ai quando STOCK_BROLL_AI_ONLY."""
        if not self.pixabay_key:
            return None

        qb = _clip_query_word_boundary(_sanitize_stock_api_query(query), 100)
        if not qb:
            return None

        url = "https://pixabay.com/api/videos/"
        params: Dict[str, Any] = {
            "key": self.pixabay_key,
            "q": qb,
            "per_page": 3,
            "orientation": _pixabay_api_orientation(orientation),
            "safesearch": "true",
        }
        if _stock_broll_ai_only():
            params["content_type"] = "ai"

        try:
            response = self._http.get(url, params=params, timeout=10)
            if response.status_code == 400 and params.get("content_type") == "ai":
                logger.warning(
                    "Pixabay rejeitou content_type=ai; nova tentativa sem filtro IA."
                )
                params = {k: v for k, v in params.items() if k != "content_type"}
                response = self._http.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()
            if data.get("hits"):
                candidates = []
                for video_data in data["hits"]:
                    duration = float(video_data.get("duration") or 0)
                    if duration < min_duration or duration > max_source_duration:
                        continue
                    videos = video_data.get("videos", {})
                    for key in ("large", "medium", "small", "tiny"):
                        variant = videos.get(key)
                        if not variant:
                            continue
                        width = int(variant.get("width") or 0)
                        height = int(variant.get("height") or 0)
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
                    "url": best_variant["url"],
                    "id": best_video["id"],
                    "duration": best_duration,
                    "width": best_variant.get("width"),
                    "height": best_variant.get("height"),
                    "fps": None,
                    "query": qb,
                }
        except Exception as e:
            logger.error("Error searching Pixabay: %s", e)

        return None

    def _search_vecteezy(
        self,
        query: str,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float,
        max_source_duration: float,
    ) -> Optional[Dict[str, Any]]:
        if self.vecteezy_account_id is None or not self.vecteezy_api_key:
            return None
        term = _clip_query_word_boundary(_sanitize_stock_api_query(query), 200)
        if not term:
            return None
        headers = {"Authorization": f"Bearer {self.vecteezy_api_key}"}
        aid = self.vecteezy_account_id
        lo = int(max(1, round(float(min_duration))))
        hi_scene = int(max(lo, round(float(max_source_duration))))
        ai_only = _stock_broll_ai_only()
        hi = _vecteezy_api_duration_hi_for_search(
            stock_broll_ai_only=ai_only,
            hi_from_scene=hi_scene,
        )
        duration_param = f"{lo}_{hi}" if lo < hi else str(lo)
        base: Dict[str, Any] = {
            "term": term,
            "content_type": "video",
            "per_page": min(30, 100),
            "page": 1,
            "duration": duration_param,
        }
        if ai_only:
            base["ai_generated"] = True

        def _ok_dim(res: Dict[str, Any]) -> bool:
            dim = res.get("dimensions") or {}
            w = int(dim.get("width") or 0)
            h = int(dim.get("height") or 0)
            if not w or not h:
                return True
            if w < min_width or h < min_height:
                return False
            if orientation == "landscape" and w < h:
                return False
            return True

        resources: List[Dict[str, Any]] = []
        try:
            r = self._http.get(
                f"{VECTEEZY_API_BASE}/v2/{aid}/resources",
                headers=headers,
                params=base,
                timeout=30,
            )
            r.raise_for_status()
            data = r.json()
            raw_list = list(data.get("resources") or [])
            if ai_only:
                raw_list = [
                    x
                    for x in raw_list
                    if isinstance(x, dict) and _vecteezy_passes_ai_only_client_filter(x)
                ]
            resources = [x for x in raw_list if isinstance(x, dict) and _ok_dim(x)]
            if not resources:
                return None
            chosen = random.choice(resources)
            rid = int(chosen["id"])
            fm = (chosen.get("file_metadata") or {}) if isinstance(chosen, dict) else {}
            sizes = fm.get("available_download_sizes") or []
            if not sizes:
                dr = self._http.get(
                    f"{VECTEEZY_API_BASE}/v2/{aid}/resources/{rid}",
                    headers=headers,
                    timeout=30,
                )
                dr.raise_for_status()
                detail = dr.json()
                fm = detail.get("file_metadata") or {}
                sizes = fm.get("available_download_sizes") or []
            file_types = fm.get("available_file_types") or []
            ext = "mp4"
            for ft in file_types:
                if isinstance(ft, dict):
                    e = (ft.get("extension") or "").lower()
                    if e == "mp4":
                        ext = "mp4"
                        break
            else:
                if file_types and isinstance(file_types[0], dict):
                    ext = (file_types[0].get("extension") or "mp4").lower() or "mp4"
            file_size = _vecteezy_pick_file_size(sizes, min_width, min_height)
            dl_r = self._http.get(
                f"{VECTEEZY_API_BASE}/v2/{aid}/resources/{rid}/download",
                headers=headers,
                params={"file_type": ext, "file_size": file_size},
                timeout=60,
            )
            dl_r.raise_for_status()
            dl_body = dl_r.json()
            url = (dl_body.get("url") or "").strip()
            st_url = (dl_body.get("download_status_url") or "").strip()
            if st_url:
                polled = _vecteezy_wait_download_url_sync(self._http, headers, st_url)
                if polled:
                    url = polled
            if not url:
                return None
            return {
                "source": "vecteezy",
                "url": url,
                "id": rid,
                "duration": None,
                "width": None,
                "height": None,
                "fps": None,
                "query": term,
            }
        except Exception as e:
            logger.error("Error searching Vecteezy: %s", e)
        return None

    def extract_keywords_from_text(self, text: str) -> List[str]:
        """
        Extract relevant keywords from narration text for video search
        """
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "may",
            "might",
            "must",
            "can",
            "this",
            "that",
            "these",
            "those",
            "i",
            "you",
            "he",
            "she",
            "it",
            "we",
            "they",
            "me",
            "him",
            "her",
            "us",
            "them",
        }

        words = re.findall(r"\b[a-zA-Z][\w-]+\b", text.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]

        phrases = []
        for i in range(len(keywords) - 1):
            phrases.append(f"{keywords[i]} {keywords[i+1]}")

        seen = set()
        ordered = []
        for term in keywords + phrases:
            if term not in seen:
                ordered.append(term)
                seen.add(term)

        return ordered[:8]
