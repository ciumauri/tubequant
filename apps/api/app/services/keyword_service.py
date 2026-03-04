"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte principal: YouTube Autocomplete Alphabet Soup
Score: posição no ranking × frequência entre queries (sem Google Trends para volume)
Trend: Google Trends como enriquecimento opcional, não bloqueante

Modos:
- rápido  (expand=False): seed + sufixos de intenção (~15 queries, ~2-3s)
- completo (expand=True) : seed + a-z + sufixos (~50 queries, ~5-8s)
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

# ---------------------------------------------------------------------------
# Mapeamentos geo/language
# ---------------------------------------------------------------------------
GEO_MAP = {"BR": "BR", "PT": "PT", "US": "US", "ES": "ES", "MX": "MX", "AR": "AR"}
HL_MAP  = {"BR": "pt-BR", "PT": "pt-PT", "US": "en-US", "ES": "es-ES", "MX": "es-MX", "AR": "es-AR"}
GL_MAP  = {"BR": "br",    "PT": "pt",    "US": "us",    "ES": "es",    "MX": "mx",    "AR": "ar"}

# ---------------------------------------------------------------------------
# Sufixos de intenção por idioma
# ---------------------------------------------------------------------------
_ALPHABET = list("abcdefghijklmnopqrstuvwxyz")

_SUFFIXES_PT = [
    "como", "como fazer", "o que é", "para que serve", "melhor", "tutorial",
    "curso", "grátis", "online", "iniciante", "avançado", "2025", "2026",
    "dicas", "passo a passo", "para iniciantes", "com", "sem", "vs",
]
_SUFFIXES_EN = [
    "how to", "what is", "best", "tutorial", "for beginners", "guide",
    "tips", "vs", "review", "2025", "2026", "free", "online", "course",
    "explained", "why", "when", "top",
]
_SUFFIXES_ES = [
    "como", "qué es", "para qué", "mejor", "tutorial", "curso",
    "gratis", "online", "principiantes", "2025", "2026", "consejos",
    "guía", "vs",
]
_SUFFIXES_BY_GEO: dict[str, list[str]] = {
    "BR": _SUFFIXES_PT, "PT": _SUFFIXES_PT,
    "US": _SUFFIXES_EN,
    "ES": _SUFFIXES_ES, "MX": _SUFFIXES_ES, "AR": _SUFFIXES_ES,
}

# ---------------------------------------------------------------------------
# Cache in-memory com TTL
# ---------------------------------------------------------------------------
_CACHE: dict[str, tuple[float, list[dict]]] = {}
_CACHE_LOCK = threading.Lock()
CACHE_TTL = 4 * 3600  # 4 horas


def _cache_get(key: str) -> list[dict] | None:
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return None
        ts, data = entry
        if time.time() - ts > CACHE_TTL:
            del _CACHE[key]
            return None
        return data


def _cache_set(key: str, data: list[dict]) -> None:
    with _CACHE_LOCK:
        _CACHE[key] = (time.time(), data)


# ---------------------------------------------------------------------------
# Dead proxy tracker (TTL 5 min) — mantido para trend enrichment
# ---------------------------------------------------------------------------
_DEAD: dict[str, float] = {}
_DEAD_LOCK = threading.Lock()
DEAD_TTL = 300


def _mark_dead(proxy: str) -> None:
    with _DEAD_LOCK:
        _DEAD[proxy] = time.time()


def _is_alive(proxy: str) -> bool:
    with _DEAD_LOCK:
        died_at = _DEAD.get(proxy)
        if died_at is None:
            return True
        if time.time() - died_at > DEAD_TTL:
            del _DEAD[proxy]
            return True
        return False


def _live_proxies(proxies: list[str]) -> list[str]:
    return [p for p in proxies if _is_alive(p)]


def _get_proxies() -> list[str]:
    try:
        from app.core.config import settings
        raw = getattr(settings, "trends_proxies", "") or ""
    except Exception:
        import os
        raw = os.environ.get("TRENDS_PROXIES", "")
    return [p.strip() for p in raw.split(",") if p.strip()] if raw.strip() else []


# ---------------------------------------------------------------------------
# YouTube Autocomplete
# ---------------------------------------------------------------------------
def _yt_autocomplete(query: str, hl: str, gl: str) -> list[str]:
    """
    Chama YouTube Suggest API e retorna lista de sugestões em ordem de relevância.
    A posição na lista importa: posição 0 = mais relevante/pesquisado.
    """
    url = "https://suggestqueries.google.com/complete/search"
    params = {"client": "firefox", "ds": "yt", "q": query, "hl": hl, "gl": gl}
    try:
        resp = requests.get(
            url, params=params, timeout=5,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list):
            return [s for s in data[1] if isinstance(s, str)]
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# Algoritmo principal: Alphabet Soup com Score por Posição + Frequência
# ---------------------------------------------------------------------------
def _alphabet_soup_scored(
    seed: str,
    hl: str,
    gl: str,
    country: str,
    expand: bool = False,
) -> list[dict]:
    """
    Executa o Alphabet Soup e calcula score baseado em:

    1. Posição no ranking: 1º lugar = 10pts, 2º = 9pts, ..., 10º = 1pt
    2. Frequência: cada query extra que retornar a keyword = +5pts bonus

    Normaliza tudo para 0-100.

    expand=False → seed + sufixos de intenção (~15 queries, rápido)
    expand=True  → seed + a-z + sufixos (~50 queries, completo)
    """
    suffixes = _SUFFIXES_BY_GEO.get(country.upper(), _SUFFIXES_EN)

    if expand:
        # Modo completo: a-z + sufixos de intenção
        queries = [seed] + [f"{seed} {c}" for c in _ALPHABET] + [f"{seed} {s}" for s in suffixes]
    else:
        # Modo rápido: seed direto + sufixos de intenção (sem a-z)
        queries = [seed] + [f"{seed} {s}" for s in suffixes]

    # kw_lower → {"keyword": str original, "raw_score": int, "count": int}
    kw_data: dict[str, dict] = {}

    def fetch(q: str) -> list[str]:
        return _yt_autocomplete(q, hl, gl)

    seed_lower = seed.lower().strip()

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch, q): q for q in queries}
        for fut in as_completed(futs):
            try:
                suggestions = fut.result()
                for pos, kw in enumerate(suggestions[:10]):
                    kl = kw.lower().strip()
                    # Ignora o seed exato mas permite variações
                    if not kl or kl == seed_lower:
                        continue
                    # Pontuação por posição: 1º=10pts, 2º=9pts...10º=1pt
                    pos_score = max(1, 10 - pos)
                    if kl not in kw_data:
                        kw_data[kl] = {"keyword": kw.strip(), "raw_score": 0, "count": 0}
                    kw_data[kl]["raw_score"] += pos_score
                    kw_data[kl]["count"] += 1
            except Exception:
                pass

    if not kw_data:
        return []

    # Normaliza raw_score para 0-100
    max_raw = max(v["raw_score"] for v in kw_data.values()) or 1

    results: list[dict] = []
    for kl, data in kw_data.items():
        normalized = round((data["raw_score"] / max_raw) * 100)
        count = data["count"]
        # Trend baseado em frequência de aparição
        trend = "up" if count >= 3 else "stable"
        results.append({
            "keyword":      data["keyword"],
            "volume_score": normalized,
            "trend":        trend,
            "frequency":    count,   # quantas queries do soup retornaram esta keyword
        })

    results.sort(key=lambda x: x["volume_score"], reverse=True)
    return results


# ---------------------------------------------------------------------------
# Enriquecimento opcional de trend via Google Trends (não bloqueante)
# ---------------------------------------------------------------------------
def _enrich_trends_async(
    results: list[dict],
    geo: str,
    hl: str,
    proxies: list[str],
    top_n: int = 20,
) -> None:
    """
    Enriquece o campo 'trend' dos top_n resultados usando Google Trends.
    Executa em background — não bloqueia o retorno principal.
    Modifica results in-place.
    """
    top_kws = [r["keyword"] for r in results[:top_n]]
    if not top_kws:
        return

    # Mapa para lookup rápido
    kw_map = {r["keyword"].lower(): r for r in results}

    batches = [top_kws[i:i + 5] for i in range(0, len(top_kws), 5)]
    live = _live_proxies(proxies) or [None]

    def _fetch_batch(batch: list[str]) -> dict[str, dict]:
        """Retorna {keyword_lower: {"trend": str, "trends_score": int}}"""
        for proxy in (live[:3] + [None]):
            try:
                from pytrends.request import TrendReq
                kwargs: dict = {"hl": hl, "tz": 180, "timeout": (4, 8)}
                if proxy:
                    kwargs["proxies"] = [proxy]
                pt = TrendReq(**kwargs)
                pt.build_payload(batch, cat=0, timeframe="today 12-m", geo=geo, gprop="youtube")
                df = pt.interest_over_time()
                if df is None or df.empty:
                    return {}
                df = df.drop(columns=["isPartial"], errors="ignore")
                out: dict[str, dict] = {}
                for kw in batch:
                    if kw not in df.columns:
                        continue
                    series = df[kw].dropna()
                    if series.empty:
                        continue
                    avg = float(series.mean())
                    trends_score = int(round(min(100.0, max(0.0, avg))))
                    n = len(series)
                    if n >= 8:
                        mid = n // 2
                        recent = float(series.iloc[-mid:].mean())
                        older  = float(series.iloc[:mid].mean())
                        if older > 0:
                            change = (recent - older) / older
                            trend = "up" if change > 0.1 else ("down" if change < -0.1 else "stable")
                        else:
                            trend = "stable"
                    else:
                        trend = "stable"
                    out[kw.lower()] = {"trend": trend, "trends_score": trends_score}
                return out
            except Exception:
                if proxy:
                    _mark_dead(proxy)
        return {}

    all_enriched: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(batches))) as ex:
        futs = [ex.submit(_fetch_batch, b) for b in batches]
        for fut in as_completed(futs):
            try:
                all_enriched.update(fut.result())
            except Exception:
                pass

    # Atualiza trend e trends_score nos resultados
    for kl, data in all_enriched.items():
        if kl in kw_map:
            kw_map[kl]["trend"] = data["trend"]
            kw_map[kl]["trends_score"] = data["trends_score"]


# ---------------------------------------------------------------------------
# Função pública
# ---------------------------------------------------------------------------
def expand_keyword_alphabet_soup(
    seed: str,
    *,
    max_suggestions: int = 50,
    country: str = "BR",
    expand: bool = False,
    use_trends: bool = True,
) -> list[dict]:
    """
    Retorna variações reais de uma Seed Keyword via YouTube Autocomplete.

    Score = posição no ranking × frequência entre queries (0-100)
    Trend = Google Trends enriquecimento (opcional, não bloqueante)

    expand=False → rápido: seed + sufixos de intenção
    expand=True  → completo: seed + a-z + sufixos
    """
    seed = (seed or "").strip()
    if not seed:
        return []

    geo     = GEO_MAP.get(country.upper(), "BR")
    hl      = HL_MAP.get(country.upper(), "pt-BR")
    gl      = GL_MAP.get(country.upper(), "br")
    proxies = _get_proxies()

    # Cache separado para modo expand
    expand_tag = "full" if expand else "quick"
    cache_key  = f"v4::{seed.lower()}::{country.upper()}::{expand_tag}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached[:max_suggestions]

    # 1) Alphabet Soup com scoring por posição + frequência
    results = _alphabet_soup_scored(seed, hl=hl, gl=gl, country=country, expand=expand)

    results = results[:max_suggestions]

    # Enriquecimento com Google Trends (trends_score + trend mais preciso)
    if use_trends and results:
        try:
            _enrich_trends_async(results, geo=geo, hl=hl, proxies=proxies, top_n=30)
        except Exception:
            pass

    _cache_set(cache_key, results)
    return results


# ---------------------------------------------------------------------------
# Tendências reais por região (YouTube Autocomplete)
# ---------------------------------------------------------------------------
# BR: sugestões por letra (a-n) em pt-BR. US: sugestões por prefixos em inglês (hl=en-US, gl=us).
_TRENDING_LETTERS_BR = list("abcdefghijklmnopqrstuvwxyz")[:14]
# Prefixos de intenção em inglês — o que pessoas nos EUA buscam no YouTube (resultado em tendências US reais)
_TRENDING_SEEDS_US = [
    "how to", "best", "what is", "top", "review", "why", "when", "vs",
    "2025", "free", "tutorial", "for beginners", "explained", "tips",
]
_TRENDING_CACHE_KEY = "trending_seeds_v3"  # v3: US = prefixos EN (tendências EUA reais)
TRENDING_CACHE_TTL = 2 * 3600  # 2 horas


def get_trending_seeds_by_region(
    countries: list[str] | None = None,
    max_per_country: int = 12,
) -> dict[str, list[str]]:
    """
    Tendências reais por região via YouTube Autocomplete.
    - Brasil: sugestões por letra (a-n) em pt-BR/gl=br.
    - Global (US): sugestões por prefixos em inglês (how to, best, etc.) em en-US/gl=us —
      o que está sendo buscado no YouTube nos EUA. Nada mocado.
    """
    if countries is None:
        countries = ["BR", "US"]
    countries = [c.upper() for c in countries if c]
    if not countries:
        return {}

    cache_key = f"{_TRENDING_CACHE_KEY}::{','.join(sorted(countries))}::{max_per_country}"
    with _CACHE_LOCK:
        entry = _CACHE.get(cache_key)
        if entry is not None:
            ts, data = entry
            if time.time() - ts <= TRENDING_CACHE_TTL:
                return data
            del _CACHE[cache_key]

    out: dict[str, list[str]] = {c: [] for c in countries}

    # Brasil: letras a-n, hl=pt-BR, gl=br
    if "BR" in countries:
        hl_br = HL_MAP.get("BR", "pt-BR")
        gl_br = GL_MAP.get("BR", "br")
        scores_br: dict[str, float] = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(_yt_autocomplete, q, hl_br, gl_br) for q in _TRENDING_LETTERS_BR]
            for fut in as_completed(futs):
                try:
                    for pos, kw in enumerate(fut.result()[:10]):
                        kl = (kw or "").strip().lower()
                        if not kl or len(kl) < 2:
                            continue
                        pos_score = max(1, 10 - pos)
                        scores_br[kl] = scores_br.get(kl, 0) + pos_score
                except Exception:
                    pass
        sorted_br = sorted(scores_br.items(), key=lambda x: -x[1])
        seen_br: set[str] = set()
        for kl, _ in sorted_br:
            if len(out["BR"]) >= max_per_country:
                break
            if kl not in seen_br:
                seen_br.add(kl)
                out["BR"].append(kl)

    # Global (US): prefixos em inglês, hl=en-US, gl=us — tendências reais dos EUA
    if "US" in countries:
        hl_us = HL_MAP.get("US", "en-US")
        gl_us = GL_MAP.get("US", "us")
        scores_us: dict[str, float] = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(_yt_autocomplete, q, hl_us, gl_us) for q in _TRENDING_SEEDS_US]
            for fut in as_completed(futs):
                try:
                    for pos, kw in enumerate(fut.result()[:10]):
                        kl = (kw or "").strip().lower()
                        if not kl or len(kl) < 2:
                            continue
                        pos_score = max(1, 10 - pos)
                        scores_us[kl] = scores_us.get(kl, 0) + pos_score
                except Exception:
                    pass
        sorted_us = sorted(scores_us.items(), key=lambda x: -x[1])
        seen_us: set[str] = set()
        for kl, _ in sorted_us:
            if len(out["US"]) >= max_per_country:
                break
            if kl not in seen_us:
                seen_us.add(kl)
                out["US"].append(kl)

    with _CACHE_LOCK:
        _CACHE[cache_key] = (time.time(), out)
    return out
