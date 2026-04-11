"""Pesquisa e URL de download em Pexels, Pixabay e Freepik.

Ordem **aleatória** entre as fontes que têm chave; se uma não devolver clipe, tenta as outras.
Usado pelo worker Celery quando VIDEO_RENDER_STRATEGY=local_stock.
Autenticação: PEXELS_API_KEY, PIXABAY_API_KEY, FREEPIK_API_KEY (pelo menos uma obrigatória).
"""

from __future__ import annotations

import logging
import os
import random
import re
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

FREEPIK_BASE = "https://api.freepik.com"

# Duração máxima do asset stock (metadados API) — evita baixar vídeos de 50s+ quando só se usa ~10s.
_DEFAULT_MAX_SOURCE_DURATION = 18.0


def _default_max_source_duration() -> float:
    raw = (os.getenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS") or "").strip()
    if raw:
        try:
            return max(3.0, float(raw))
        except ValueError:
            pass
    return _DEFAULT_MAX_SOURCE_DURATION


def _parse_freepik_duration(raw: str | None) -> float:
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


def _variant_pick_key(width: int, height: int) -> tuple[int, int]:
    """
    Escolha do ficheiro a baixar: prioriza ≤1920px no lado maior (menos RAM/tempo), depois ≤2560, depois o resto;
    dentro do mesmo nível, menos pixels totais (ficheiros mais leves).
    """
    max_side = max(int(width), int(height))
    if max_side <= 1920:
        tier = 0
    elif max_side <= 2560:
        tier = 1
    else:
        tier = 2
    return (tier, width * height)


def _env_flag_true(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in ("1", "true", "yes", "on")


def _sanitize_stock_api_query(q: str) -> str:
    """Normaliza espaços e remove aspas/apóstrofos — mesmo texto, mais compatível com APIs (evita 400/403)."""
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


def _pixabay_query_max_len() -> int:
    raw = (os.getenv("STOCK_BROLL_PIXABAY_MAX_QUERY_LENGTH") or "").strip()
    if raw:
        try:
            return max(20, min(200, int(raw)))
        except ValueError:
            pass
    return 100


def _pexels_query_max_len() -> int:
    raw = (os.getenv("STOCK_BROLL_PEXELS_MAX_QUERY_LENGTH") or "").strip()
    if raw:
        try:
            return max(40, min(500, int(raw)))
        except ValueError:
            pass
    return 280


def _freepik_query_max_len() -> int:
    raw = (os.getenv("STOCK_BROLL_FREEPIK_MAX_QUERY_LENGTH") or "").strip()
    if raw:
        try:
            return max(40, min(400, int(raw)))
        except ValueError:
            pass
    return 200


def _pexels_try_queries(sanitized: str) -> list[str]:
    """Variações do **mesmo** prompt: mais longa primeiro; se a API recusar (403), tenta mais curta."""
    cap = _pexels_query_max_len()
    full = _clip_query_word_boundary(sanitized, cap)
    out: list[str] = []
    if full:
        out.append(full)
    if len(sanitized) > 90:
        short = _clip_query_word_boundary(sanitized, min(100, cap))
        if short and short not in out:
            out.append(short)
    return out


class StockBrollProvider:
    """Por pedido: ordem aleatória entre Pexels / Pixabay / Freepik (só os configurados), com fallback."""

    def __init__(self) -> None:
        self.pexels_key = (os.getenv("PEXELS_API_KEY") or "").strip()
        self.pixabay_key = (os.getenv("PIXABAY_API_KEY") or "").strip()
        self.freepik_key = (os.getenv("FREEPIK_API_KEY") or "").strip()
        if _env_flag_true("STOCK_BROLL_DISABLE_FREEPIK"):
            self.freepik_key = ""

    def any_configured(self) -> bool:
        return bool(self.pexels_key or self.pixabay_key or self.freepik_key)

    async def find_download_url(
        self,
        client: httpx.AsyncClient,
        query: str,
        *,
        orientation: str = "landscape",
        min_width: int = 1280,
        min_height: int = 720,
        min_duration: float = 2.0,
        max_source_duration: float | None = None,
        stock_pick_offset: int = 0,
    ) -> Optional[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return None

        max_src = float(max_source_duration) if max_source_duration is not None else _default_max_source_duration()
        max_src = max(float(min_duration) + 0.01, max_src)

        providers: list[tuple[str, Any]] = []
        if self.pexels_key:
            providers.append(("pexels", self._search_pexels))
        if self.pixabay_key:
            providers.append(("pixabay", self._search_pixabay))
        if self.freepik_key:
            providers.append(("freepik", self._search_freepik))
        random.shuffle(providers)

        for name, fn in providers:
            try:
                hit = await fn(
                    client,
                    q,
                    orientation=orientation,
                    min_width=min_width,
                    min_height=min_height,
                    min_duration=min_duration,
                    max_source_duration=max_src,
                    stock_pick_offset=stock_pick_offset,
                )
                if hit:
                    logger.info("Stock B-roll: fonte=%s query=%r", name, q[:80])
                    return hit
            except Exception as exc:  # noqa: BLE001
                logger.warning("Stock B-roll %s falhou para %r: %s", name, q[:80], exc)

        logger.warning("Stock B-roll: nenhum clipe para query=%r", q[:80])
        return None

    async def _search_pexels(
        self,
        client: httpx.AsyncClient,
        query: str,
        *,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float,
        max_source_duration: float,
        stock_pick_offset: int = 0,
    ) -> Optional[dict[str, Any]]:
        if not self.pexels_key:
            return None
        try_list = _pexels_try_queries(_sanitize_stock_api_query(query))
        if not try_list:
            return None
        last_http: httpx.HTTPStatusError | None = None
        data: dict[str, Any] | None = None
        qa_used = ""
        for qa in try_list:
            try:
                r = await client.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": self.pexels_key},
                    params={"query": qa, "per_page": 15, "orientation": orientation},
                    timeout=30.0,
                )
                r.raise_for_status()
                data = r.json()
                qa_used = qa
                last_http = None
                break
            except httpx.HTTPStatusError as e:
                last_http = e
                if e.response.status_code == 403 and qa != try_list[-1]:
                    logger.debug(
                        "Pexels 403 com query longa; a repetir com termo mais curto do mesmo prompt."
                    )
                    continue
                raise
        if last_http is not None:
            raise last_http
        if not data:
            return None
        videos = data.get("videos") or []
        per_video: list[list[tuple[tuple[int, int], dict, dict, float]]] = []
        for video_data in videos:
            video_duration = float(video_data.get("duration") or 0)
            if video_duration < min_duration or video_duration > max_source_duration:
                continue
            row: list[tuple[tuple[int, int], dict, dict, float]] = []
            for video_file in video_data.get("video_files", []) or []:
                width = int(video_file.get("width") or 0)
                height = int(video_file.get("height") or 0)
                if width < min_width or height < min_height:
                    continue
                if orientation == "landscape" and width < height:
                    continue
                key = _variant_pick_key(width, height)
                row.append((key, video_data, video_file, video_duration))
            if row:
                per_video.append(row)
        if not per_video:
            return None
        vidx = max(0, int(stock_pick_offset)) % len(per_video)
        pool = per_video[vidx]
        _, best_video, best_file, best_duration = min(pool, key=lambda x: x[0])
        link = (best_file.get("link") or "").strip()
        if not link:
            return None
        return {
            "source": "pexels",
            "url": link,
            "id": best_video.get("id"),
            "duration": best_duration,
            "width": best_file.get("width"),
            "height": best_file.get("height"),
            "query": qa_used,
        }

    async def _search_pixabay(
        self,
        client: httpx.AsyncClient,
        query: str,
        *,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float,
        max_source_duration: float,
        stock_pick_offset: int = 0,
    ) -> Optional[dict[str, Any]]:
        if not self.pixabay_key:
            return None
        qb = _clip_query_word_boundary(
            _sanitize_stock_api_query(query), _pixabay_query_max_len()
        )
        if not qb:
            return None
        r = await client.get(
            "https://pixabay.com/api/videos/",
            params={
                "key": self.pixabay_key,
                "q": qb,
                "per_page": 10,
                "orientation": orientation,
                "safesearch": "true",
            },
            timeout=30.0,
        )
        r.raise_for_status()
        data = r.json()
        hits = data.get("hits") or []
        per_hit_best: list[tuple[tuple[int, int], dict, dict, float]] = []
        for video_data in hits:
            duration = float(video_data.get("duration") or 0)
            if duration < min_duration or duration > max_source_duration:
                continue
            videos = video_data.get("videos", {}) or {}
            row: list[tuple[tuple[int, int], dict, dict, float]] = []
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
                row.append((pick, video_data, variant, duration))
            if row:
                per_hit_best.append(min(row, key=lambda x: x[0]))
        if not per_hit_best:
            return None
        hidx = max(0, int(stock_pick_offset)) % len(per_hit_best)
        _, best_video, best_variant, best_duration = per_hit_best[hidx]
        url = (best_variant.get("url") or "").strip()
        if not url:
            return None
        return {
            "source": "pixabay",
            "url": url,
            "id": best_video.get("id"),
            "duration": best_duration,
            "width": best_variant.get("width"),
            "height": best_variant.get("height"),
            "query": qb,
        }

    async def _search_freepik(
        self,
        client: httpx.AsyncClient,
        query: str,
        *,
        orientation: str,
        min_width: int,
        min_height: int,
        min_duration: float,
        max_source_duration: float,
        stock_pick_offset: int = 0,
    ) -> Optional[dict[str, Any]]:
        if not self.freepik_key:
            return None
        qf = _clip_query_word_boundary(
            _sanitize_stock_api_query(query), _freepik_query_max_len()
        )
        if not qf:
            return None
        headers = {
            "x-freepik-api-key": self.freepik_key,
            "Accept-Language": "en-US",
        }
        ar = "16:9" if orientation == "landscape" else "9:16" if orientation == "portrait" else "16:9"
        params = [
            ("term", qf),
            ("page", "1"),
            ("order", "relevance"),
            ("filters[aspect_ratio][]", ar),
        ]
        r = await client.get(f"{FREEPIK_BASE}/v1/videos", headers=headers, params=params, timeout=30.0)
        if r.status_code >= 400:
            logger.debug("Freepik search HTTP %s: %s", r.status_code, r.text[:200])
            return None
        payload = r.json()
        items = payload.get("data")
        if not isinstance(items, list):
            return None

        eligible: list[Any] = []
        for item in items[:12]:
            vid = item.get("id")
            if vid is None:
                continue
            dur = _parse_freepik_duration(item.get("duration"))
            if dur > 0 and dur < min_duration:
                continue
            if dur > 0 and dur > max_source_duration:
                continue
            eligible.append(item)
        if not eligible:
            return None
        rot = max(0, int(stock_pick_offset)) % len(eligible)
        ordered = eligible[rot:] + eligible[:rot]
        for item in ordered:
            vid = item.get("id")
            dur = _parse_freepik_duration(item.get("duration"))
            url, abort_rest = await self._freepik_resolve_download_url(
                client, int(vid), headers, min_width=min_width, min_height=min_height
            )
            if url:
                return {
                    "source": "freepik",
                    "url": url,
                    "id": vid,
                    "duration": dur or min_duration,
                    "query": qf,
                }
            if abort_rest:
                break
        return None

    async def _freepik_resolve_download_url(
        self,
        client: httpx.AsyncClient,
        video_id: int,
        headers: dict[str, str],
        *,
        min_width: int,
        min_height: int,
    ) -> tuple[Optional[str], bool]:
        """Devolve (url ou None, abortar_restantes). abortar_restantes=True em 403 no download (não percorrer mais ids nesta pesquisa)."""
        r = await client.get(f"{FREEPIK_BASE}/v1/videos/{video_id}", headers=headers, timeout=30.0)
        if r.status_code >= 400:
            return None, False
        data = (r.json() or {}).get("data") or {}
        options = data.get("options") or []
        best: dict[str, Any] | None = None
        best_key: tuple[int, int] | None = None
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
        if not best:
            return None, False
        opt_id = best.get("id")
        if opt_id is None:
            return None, False
        r2 = await client.get(
            f"{FREEPIK_BASE}/v1/videos/{video_id}/options/{opt_id}/download",
            headers=headers,
            timeout=90.0,
        )
        if r2.status_code == 403:
            logger.debug(
                "Freepik download 403 (opção) video_id=%s — a tentar outro provedor; próxima cena volta a baralhar.",
                video_id,
            )
            return None, True
        if r2.status_code < 400:
            dl = (r2.json() or {}).get("data") or {}
            url = (dl.get("url") or "").strip()
            if url:
                return url, False

        # Fallback: endpoint agregado documentado em https://docs.freepik.com/api-reference/videos/videos-api
        r3 = await client.get(
            f"{FREEPIK_BASE}/v1/videos/{video_id}/download",
            headers=headers,
            timeout=90.0,
        )
        if r3.status_code == 403:
            logger.debug(
                "Freepik download 403 (agregado) video_id=%s — a tentar outro provedor; próxima cena volta a baralhar.",
                video_id,
            )
            return None, True
        if r3.status_code >= 400:
            logger.debug("Freepik download (fallback) HTTP %s", r3.status_code)
            return None, False
        dl2 = (r3.json() or {}).get("data") or {}
        u = (dl2.get("url") or "").strip() or None
        return u, False
