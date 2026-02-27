"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte exclusiva: Google Trends (pytrends) com gprop='youtube'.

Otimizações de latência:
1. Cache in-memory (TTL 4h) — requests repetidas retornam instantâneo
2. Dead proxy tracker (TTL 5min) — proxies com falha recente são ignorados
3. Batches paralelos — ThreadPoolExecutor, cada batch usa um proxy diferente
4. Timeout reduzido (5s/10s) — falha rápida ao invés de esperar 30s
5. Proxy round-robin — distribui carga entre os proxies disponíveis

Nota: retries=0 intencional no TrendReq — evita TypeError com urllib3 >= 2.0
(method_whitelist foi removido no urllib3 2.0+).
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

GEO_MAP = {"BR": "BR", "PT": "PT", "US": "US", "ES": "ES", "MX": "MX", "AR": "AR"}
HL_MAP  = {"BR": "pt-BR", "PT": "pt-PT", "US": "en-US", "ES": "es-ES", "MX": "es-MX", "AR": "es-AR"}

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
# Dead proxy tracker (TTL 5 min)
# ---------------------------------------------------------------------------
_DEAD: dict[str, float] = {}
_DEAD_LOCK = threading.Lock()
DEAD_TTL = 300  # 5 minutos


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


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
def _get_proxies() -> list[str]:
    try:
        from app.core.config import settings
        raw = getattr(settings, "trends_proxies", "") or ""
    except Exception:
        import os
        raw = os.environ.get("TRENDS_PROXIES", "")
    return [p.strip() for p in raw.split(",") if p.strip()] if raw.strip() else []


def _build_trendreq(hl: str, proxy: str | None = None):
    from pytrends.request import TrendReq
    kwargs: dict = {"hl": hl, "tz": 180, "timeout": (5, 10)}  # timeout reduzido
    if proxy:
        kwargs["proxies"] = [proxy]
    return TrendReq(**kwargs)


# ---------------------------------------------------------------------------
# Rotação de proxy com dead tracker
# ---------------------------------------------------------------------------
def _call_with_rotation(fn, hl: str, proxies: list[str], max_attempts: int = 5):
    """
    Tenta fn(trendreq) com proxies vivos em ordem.
    Marca dead os que falharem. Fallback sem proxy ao final.
    """
    live = _live_proxies(proxies)
    candidates: list[str | None] = live[:max_attempts] + [None]

    last_exc: Exception | None = None
    for proxy in candidates:
        try:
            pt = _build_trendreq(hl, proxy)
            result = fn(pt)
            return result
        except Exception as exc:
            if proxy:
                _mark_dead(proxy)
            last_exc = exc
            time.sleep(0.2)

    raise last_exc or RuntimeError("Todos os proxies falharam.")


# ---------------------------------------------------------------------------
# Processamento do DataFrame retornado pelo interest_over_time
# ---------------------------------------------------------------------------
def _process_df(df, keywords: list[str]) -> dict[str, tuple[float, str]]:
    if df is None or df.empty:
        return {}

    df = df.drop(columns=["isPartial"], errors="ignore")
    result: dict[str, tuple[float, str]] = {}

    for kw in keywords:
        if kw not in df.columns:
            continue
        series = df[kw].dropna()
        if series.empty:
            continue
        avg = float(series.mean())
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
        result[kw] = (min(100.0, max(0.0, avg)), trend)

    return result


# ---------------------------------------------------------------------------
# Busca de scores em paralelo
# ---------------------------------------------------------------------------
def _fetch_scores_parallel(
    keywords: list[str],
    geo: str,
    hl: str,
    proxies: list[str],
) -> dict[str, tuple[float, str]]:
    """
    Divide keywords em lotes de 5 e executa todos em paralelo.
    Cada lote usa um proxy diferente (round-robin nos proxies vivos).
    """
    if not keywords:
        return {}

    batches = [keywords[i : i + 5] for i in range(0, len(keywords), 5)]
    live = _live_proxies(proxies) or [None]

    def fetch_batch(idx: int, batch: list[str]) -> dict[str, tuple[float, str]]:
        # Atribui proxy por round-robin; tenta próximos se falhar
        start = idx % len(live)
        ordered = live[start:] + live[:start] + [None]

        last_exc: Exception | None = None
        for proxy in ordered[:5]:
            try:
                def _fn(pt, b=batch):
                    pt.build_payload(b, cat=0, timeframe="today 3-m", geo=geo, gprop="youtube")
                    return pt.interest_over_time()

                pt = _build_trendreq(hl, proxy)
                df = _fn(pt)
                return _process_df(df, batch)
            except Exception as exc:
                if proxy:
                    _mark_dead(proxy)
                last_exc = exc
                time.sleep(0.2)

        return {}

    all_scores: dict[str, tuple[float, str]] = {}
    max_workers = min(4, len(batches))

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_batch, i, batch): i for i, batch in enumerate(batches)}
        for future in as_completed(futures):
            try:
                all_scores.update(future.result())
            except Exception:
                pass

    return all_scores


# ---------------------------------------------------------------------------
# Função pública
# ---------------------------------------------------------------------------
def expand_keyword_alphabet_soup(
    seed: str,
    *,
    max_suggestions: int = 20,
    country: str = "BR",
    use_trends: bool = True,
) -> list[dict]:
    """
    Retorna variações reais de uma Seed Keyword usando Google Trends (gprop=youtube).

    Fluxo:
    1. Cache hit → retorna instantâneo (TTL 4h)
    2. related_queries() → variações long-tail reais
    3. interest_over_time() em paralelo → scores 0-100 e trend
    4. Salva no cache e retorna

    Otimizações ativas: cache TTL, dead proxy tracker, batches paralelos,
    timeout reduzido, proxy round-robin.
    """
    seed = (seed or "").strip()
    if not seed:
        return []

    geo     = GEO_MAP.get(country.upper(), "BR")
    hl      = HL_MAP.get(country.upper(), "pt-BR")
    proxies = _get_proxies()

    # 1) Cache hit
    cache_key = f"{seed.lower()}::{country.upper()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached[:max_suggestions]

    # 2) Buscar variações via related_queries
    keywords_to_score: list[str] = [seed]

    def _fetch_related(pt):
        pt.build_payload([seed], cat=0, timeframe="today 3-m", geo=geo, gprop="youtube")
        return pt.related_queries()

    related = _call_with_rotation(_fetch_related, hl, proxies)

    if related and seed in related:
        for df_key in ("top", "rising"):
            df = related[seed].get(df_key)
            if df is not None and not df.empty and "query" in df.columns:
                for q in df["query"].dropna().astype(str).tolist():
                    q = q.strip()
                    if q and q.lower() != seed.lower() and q not in keywords_to_score:
                        keywords_to_score.append(q)
                        if len(keywords_to_score) >= max_suggestions:
                            break
            if len(keywords_to_score) >= max_suggestions:
                break

    # Pausa mínima entre related_queries e interest_over_time
    time.sleep(0.3 if proxies else 1.0)

    # 3) Buscar scores em paralelo
    all_scores = _fetch_scores_parallel(keywords_to_score, geo, hl, proxies)

    # 4) Montar resultado
    results: list[dict] = []
    for kw in keywords_to_score:
        if kw in all_scores:
            vol, trend = all_scores[kw]
            results.append({
                "keyword":      kw,
                "volume_score": int(round(vol)),
                "trend":        trend,
            })

    results.sort(key=lambda x: x["volume_score"], reverse=True)
    results = results[:max_suggestions]

    # 5) Salvar no cache
    _cache_set(cache_key, results)

    return results
