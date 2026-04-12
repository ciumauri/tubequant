"""Pesquisa e URL de download em Pexels, Pixabay e Vecteezy.

Ordem **aleatória** entre as fontes configuradas; se uma não devolver clipe, tenta a seguinte.

**Filtro “só vídeo gerado por IA”** (`STOCK_BROLL_AI_ONLY`, predefinição ativa): a API **Pexels**
não expõe filtro de IA para vídeo — o Pexels **nunca** aplica esse critério. O filtro aplica-se
apenas a **Pixabay** (`content_type=ai`) e **Vecteezy** (filtro no JSON por recurso; pesquisa com
teto de duração alargado em só-IA porque clipes IA costumam ser 4K e mais longos). Quais destas duas
entram na rotação em modo só-IA vêm de `STOCK_BROLL_AI_ONLY_SOURCES` (env) ou de
`ai_only_stock_sources` no admin / BD.
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import re
import time
from typing import Any, Optional

import httpx

from app.services.stock_video_platform_settings_service import ResolvedStockVideoConfig

logger = logging.getLogger(__name__)

# Duração máxima do asset stock (metadados API) — evita baixar vídeos de 50s+ quando só se usa ~10s.
_DEFAULT_MAX_SOURCE_DURATION = 18.0

VECTEEZY_API_BASE = "https://api.vecteezy.com"


def _default_max_source_duration() -> float:
    raw = (os.getenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS") or "").strip()
    if raw:
        try:
            return max(3.0, float(raw))
        except ValueError:
            pass
    return _DEFAULT_MAX_SOURCE_DURATION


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


def _vecteezy_term_max_len() -> int:
    raw = (os.getenv("STOCK_BROLL_VECTEEZY_MAX_QUERY_LENGTH") or "").strip()
    if raw:
        try:
            return max(20, min(300, int(raw)))
        except ValueError:
            pass
    return 200


def _stock_query_variants(primary: str) -> list[str]:
    """
    Várias tentativas de pesquisa: prompts longos ou muito específicos devolvem 0 hits,
    sobretudo com só-vídeo-IA (Pixabay ``content_type=ai``, filtro ``ai_generated`` na Vecteezy).
    """
    p = (primary or "").strip()
    seen: set[str] = set()
    out: list[str] = []

    def add(s: str) -> None:
        t = (s or "").strip()
        if len(t) < 2:
            return
        k = t.lower()
        if k in seen:
            return
        seen.add(k)
        out.append(t)

    add(p)
    san = _sanitize_stock_api_query(p)
    words = [w for w in re.split(r"\s+", san) if len(w) > 2][:14]
    if len(words) >= 6:
        add(" ".join(words[:5]))
    if len(words) >= 4:
        add(" ".join(words[:3]))
    if len(words) >= 3:
        add(" ".join(words[:2]))
    for fb in (
        "abstract technology",
        "business finance",
        "office workspace",
        "data visualization",
        "cinematic background",
    ):
        add(fb)
    return out[:8]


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


def _pixabay_api_orientation(orientation: str) -> str:
    """Pexels usa landscape/portrait; Pixabay na API de vídeo usa horizontal/vertical."""
    o = (orientation or "").strip().lower()
    if o == "landscape":
        return "horizontal"
    if o == "portrait":
        return "vertical"
    if o in ("horizontal", "vertical", "all"):
        return o
    return "all"


def _vecteezy_api_duration_hi_for_search(*, stock_broll_ai_only: bool, hi_from_scene: int) -> int:
    """
    Teto superior (s) do parâmetro ``duration`` na listagem Vecteezy (ex.: ``2_120``).

    Vídeos IA na Vecteezy costumam ser 4K e **mais longos**; com só-IA, o teto derivado da cena
    (ex. 12s) produz ``duration=2_12`` e a API devolve lista vazia. Alargamos só o intervalo da
    **pesquisa** — o uso no timeline continua limitado pelo MoviePy.
    """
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


def _vecteezy_passes_ai_only_client_filter(res: dict[str, Any]) -> bool:
    """
    Modo só-IA na Vecteezy: o OpenAPI (https://api.vecteezy.com/api-docs/api/v2/swagger.json) diz que
    o query param ``ai_generated`` é para photos/pngs; o site usa URLs diferentes para vídeo. Não
    assumimos que o filtro da UI = mesmo comportamento no ``GET /v2/.../resources`` — ver
    ``scripts/vecteezy-api-probe.sh``. Aqui filtramos no JSON por recurso; campo ausente = aceitar
    (muitos planos omitem); excluímos só não-IA explícito.
    """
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
        return ag != 0
    return True


def _vecteezy_pick_file_size(sizes: list[Any], min_w: int, min_h: int) -> str:
    eligible: list[tuple[int, str]] = []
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


async def _vecteezy_wait_download_url(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    status_url: str,
    *,
    timeout: float = 120.0,
) -> str | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = await client.get(status_url, headers=headers, timeout=60.0)
        r.raise_for_status()
        body = r.json()
        url = (body.get("url") or "").strip()
        if url:
            return url
        await asyncio.sleep(1.0)
    return None


class StockBrollProvider:
    """Ordem aleatória entre Pexels / Pixabay / Vecteezy (só os configurados e ativos), com fallback."""

    def __init__(
        self,
        *,
        pexels_key: str = "",
        pexels_enabled: bool = True,
        pixabay_key: str = "",
        pixabay_enabled: bool = True,
        vecteezy_account_id: Optional[int] = None,
        vecteezy_key: str = "",
        vecteezy_enabled: bool = True,
        stock_broll_ai_only: bool = True,
        ai_only_use_pixabay: bool = True,
        ai_only_use_vecteezy: bool = True,
    ) -> None:
        self.pexels_enabled = pexels_enabled
        self.pixabay_enabled = pixabay_enabled
        self.vecteezy_enabled = vecteezy_enabled
        self.stock_broll_ai_only = stock_broll_ai_only
        self.ai_only_use_pixabay = ai_only_use_pixabay
        self.ai_only_use_vecteezy = ai_only_use_vecteezy
        self.pexels_key = (pexels_key or "").strip() if pexels_enabled else ""
        self.pixabay_key = (pixabay_key or "").strip() if pixabay_enabled else ""
        self.vecteezy_key = (vecteezy_key or "").strip() if vecteezy_enabled else ""
        self.vecteezy_account_id = vecteezy_account_id if vecteezy_enabled else None

    @classmethod
    def from_env(cls) -> StockBrollProvider:
        """Apenas variáveis de ambiente (ex.: worker sem sessão DB ou testes)."""
        raw_acc = (os.getenv("VECTEEZY_ACCOUNT_ID") or "").strip()
        acc: Optional[int] = None
        if raw_acc:
            try:
                acc = int(raw_acc)
            except ValueError:
                logger.warning("VECTEEZY_ACCOUNT_ID inválido: %r", raw_acc)
        v = (os.getenv("STOCK_BROLL_AI_ONLY") or "1").strip().lower()
        ai = v not in ("0", "false", "no", "off")
        raw_src = (os.getenv("STOCK_BROLL_AI_ONLY_SOURCES") or "pixabay,vecteezy").strip().lower()
        parts = {p.strip() for p in raw_src.split(",") if p.strip()}
        apx = avz = True
        if parts:
            apx = "pixabay" in parts
            avz = "vecteezy" in parts
            if not apx and not avz:
                apx = avz = True
        return cls(
            pexels_key=os.getenv("PEXELS_API_KEY") or "",
            pexels_enabled=True,
            pixabay_key=os.getenv("PIXABAY_API_KEY") or "",
            pixabay_enabled=True,
            vecteezy_account_id=acc,
            vecteezy_key=os.getenv("VECTEEZY_API_KEY") or "",
            vecteezy_enabled=True,
            stock_broll_ai_only=ai,
            ai_only_use_pixabay=apx,
            ai_only_use_vecteezy=avz,
        )

    @classmethod
    def from_resolved(cls, r: ResolvedStockVideoConfig) -> StockBrollProvider:
        """Config efetiva (platform_settings + .env), usada pelo Celery com DB."""
        return cls(
            pexels_key=r.pexels_key,
            pexels_enabled=r.pexels_enabled,
            pixabay_key=r.pixabay_key,
            pixabay_enabled=r.pixabay_enabled,
            vecteezy_account_id=r.vecteezy_account_id,
            vecteezy_key=r.vecteezy_api_key,
            vecteezy_enabled=r.vecteezy_enabled,
            stock_broll_ai_only=r.stock_broll_ai_only,
            ai_only_use_pixabay=r.ai_only_use_pixabay,
            ai_only_use_vecteezy=r.ai_only_use_vecteezy,
        )

    def any_configured(self) -> bool:
        vz = (
            self.vecteezy_enabled
            and self.vecteezy_account_id is not None
            and bool(self.vecteezy_key)
        )
        pe = self.pexels_enabled and bool(self.pexels_key)
        pi = self.pixabay_enabled and bool(self.pixabay_key)
        return pe or pi or vz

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
            if not self.stock_broll_ai_only or self.ai_only_use_pixabay:
                providers.append(("pixabay", self._search_pixabay))
        if self.vecteezy_account_id is not None and self.vecteezy_key:
            if not self.stock_broll_ai_only or self.ai_only_use_vecteezy:
                providers.append(("vecteezy", self._search_vecteezy))
        shuffled = list(providers)
        random.shuffle(shuffled)

        variants = _stock_query_variants(q)
        for i, variant in enumerate(variants):
            if i > 0:
                logger.info(
                    "Stock B-roll: nova tentativa com termo alternativo (%s/%s) query=%r",
                    i + 1,
                    len(variants),
                    variant[:80],
                )
            for name, fn in shuffled:
                try:
                    hit = await fn(
                        client,
                        variant,
                        orientation=orientation,
                        min_width=min_width,
                        min_height=min_height,
                        min_duration=min_duration,
                        max_source_duration=max_src,
                        stock_pick_offset=stock_pick_offset,
                    )
                    if hit:
                        logger.info("Stock B-roll: fonte=%s query=%r", name, variant[:80])
                        return hit
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Stock B-roll %s falhou para %r: %s", name, variant[:80], exc
                    )

        logger.warning(
            "Stock B-roll: nenhum clipe após %d variantes de pesquisa; original=%r",
            len(variants),
            q[:80],
        )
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
        # API Pexels: sem parâmetro de “só IA” para vídeo — não aplicar STOCK_BROLL_AI_ONLY aqui.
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
        params: dict[str, Any] = {
            "key": self.pixabay_key,
            "q": qb,
            "per_page": 10,
            "orientation": _pixabay_api_orientation(orientation),
            "safesearch": "true",
        }
        if self.stock_broll_ai_only:
            params["content_type"] = "ai"

        r = await client.get(
            "https://pixabay.com/api/videos/",
            params=params,
            timeout=30.0,
        )
        if r.status_code == 400 and params.get("content_type") == "ai":
            logger.warning(
                "Pixabay rejeitou content_type=ai; nova tentativa sem filtro IA (API pode não suportar este parâmetro)."
            )
            params = {k: v for k, v in params.items() if k != "content_type"}
            r = await client.get("https://pixabay.com/api/videos/", params=params, timeout=30.0)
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

    async def _search_vecteezy(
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
        if self.vecteezy_account_id is None or not self.vecteezy_key:
            return None
        term = _clip_query_word_boundary(
            _sanitize_stock_api_query(query), _vecteezy_term_max_len()
        )
        if not term:
            return None
        headers = {"Authorization": f"Bearer {self.vecteezy_key}"}
        aid = self.vecteezy_account_id
        lo = int(max(1, round(float(min_duration))))
        hi_scene = int(max(lo, round(float(max_source_duration))))
        hi = _vecteezy_api_duration_hi_for_search(
            stock_broll_ai_only=self.stock_broll_ai_only,
            hi_from_scene=hi_scene,
        )
        duration_param = f"{lo}_{hi}" if lo < hi else str(lo)
        base: dict[str, Any] = {
            "term": term,
            "content_type": "video",
            "per_page": min(30, 100),
            "page": 1,
        }
        # Sem ``duration``: último recurso se o intervalo ainda não devolver hits (catálogo IA).
        duration_attempts: list[dict[str, Any]] = [{"duration": duration_param}]
        if self.stock_broll_ai_only:
            duration_attempts.append({})

        def _ok_dim(res: dict[str, Any]) -> bool:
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

        resources: list[dict[str, Any]] = []
        for extra in duration_attempts:
            params = {**base, **extra}
            r = await client.get(
                f"{VECTEEZY_API_BASE}/v2/{aid}/resources",
                headers=headers,
                params=params,
                timeout=30.0,
            )
            r.raise_for_status()
            data = r.json()
            raw_list = list(data.get("resources") or [])
            if self.stock_broll_ai_only:
                raw_list = [
                    x
                    for x in raw_list
                    if isinstance(x, dict) and _vecteezy_passes_ai_only_client_filter(x)
                ]
            resources = [x for x in raw_list if isinstance(x, dict) and _ok_dim(x)]
            if resources:
                break
        if not resources:
            return None
        idx = max(0, int(stock_pick_offset)) % len(resources)
        chosen = resources[idx]
        rid = int(chosen["id"])
        detail: dict[str, Any] = chosen
        fm = (chosen.get("file_metadata") or {}) if isinstance(chosen, dict) else {}
        sizes = fm.get("available_download_sizes") or []
        if not sizes:
            dr = await client.get(
                f"{VECTEEZY_API_BASE}/v2/{aid}/resources/{rid}",
                headers=headers,
                timeout=30.0,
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
        dl_r = await client.get(
            f"{VECTEEZY_API_BASE}/v2/{aid}/resources/{rid}/download",
            headers=headers,
            params={"file_type": ext, "file_size": file_size},
            timeout=60.0,
        )
        dl_r.raise_for_status()
        dl_body = dl_r.json()
        url = (dl_body.get("url") or "").strip()
        st_url = (dl_body.get("download_status_url") or "").strip()
        if st_url:
            polled = await _vecteezy_wait_download_url(client, headers, st_url)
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
            "query": term,
        }
