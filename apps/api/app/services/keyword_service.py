"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte exclusiva: Google Trends (pytrends) com gprop='youtube'.
- related_queries() → variações que as pessoas realmente buscam
- interest_over_time() → Search_Volume_Score (0-100) real
- Trend calculado: recente vs anterior

Proxy: defina TRENDS_PROXIES no .env para rotacionar IPs e evitar rate limit 429.
Formato: http://user:pass@ip1:port,http://user:pass@ip2:port

Nota: pytrends com retries>0 falha no urllib3 2.x (method_whitelist removido).
Solução: retries=0 no TrendReq; rotação de proxy é feita manualmente aqui.
"""

from __future__ import annotations

import time

GEO_MAP = {"BR": "BR", "PT": "PT", "US": "US", "ES": "ES", "MX": "MX", "AR": "AR"}
HL_MAP  = {"BR": "pt-BR", "PT": "pt-PT", "US": "en-US", "ES": "es-ES", "MX": "es-MX", "AR": "es-AR"}


def _get_proxies() -> list[str]:
    """
    Lê TRENDS_PROXIES do .env.
    Retorna lista de proxies HTTP ou lista vazia (sem proxy).
    Formato esperado: http://user:pass@ip:port,http://ip2:port
    """
    try:
        from app.core.config import settings
        raw = getattr(settings, "trends_proxies", "") or ""
    except Exception:
        import os
        raw = os.environ.get("TRENDS_PROXIES", "")

    if not raw.strip():
        return []

    return [p.strip() for p in raw.split(",") if p.strip()]


def _build_trendreq(hl: str, proxy: str | None = None):
    """
    Cria instância TrendReq para um único proxy (ou sem proxy).

    IMPORTANTE: retries=0 (padrão) para evitar bug pytrends + urllib3 2.x
    (method_whitelist foi removido no urllib3 2.0+).
    A rotação entre proxies é feita manualmente em _call_with_proxy_rotation().
    """
    from pytrends.request import TrendReq

    if proxy:
        return TrendReq(
            hl=hl,
            tz=180,
            timeout=(10, 30),
            proxies=[proxy],
            # retries=0 intencional — evita TypeError com urllib3 >= 2.0
        )

    return TrendReq(hl=hl, tz=180, timeout=(10, 30))


def _call_with_proxy_rotation(fn, hl: str, proxies: list[str]):
    """
    Tenta executar fn(trendreq) com cada proxy da lista até obter sucesso.
    Se todos falharem (ou não houver proxies), tenta sem proxy.
    fn recebe uma instância TrendReq pronta e retorna o resultado.
    """
    candidates = list(proxies) + [None]  # None = sem proxy como último recurso

    last_exc: Exception | None = None
    for proxy in candidates:
        try:
            pt = _build_trendreq(hl, proxy)
            return fn(pt)
        except Exception as exc:
            last_exc = exc
            time.sleep(0.5)
            continue

    raise last_exc or RuntimeError("Todos os proxies falharam.")


def _get_trends_scores(
    keywords: list[str],
    geo: str,
    hl: str,
    proxies: list[str],
) -> dict[str, tuple[float, str]]:
    """
    Busca Search_Volume_Score e Trend para cada keyword via Google Trends.
    Retorna dict: keyword -> (volume_score 0-100, trend: "up"|"down"|"stable")
    """
    if not keywords:
        return {}

    def _fetch(pt):
        pt.build_payload(keywords, cat=0, timeframe="today 3-m", geo=geo, gprop="youtube")
        return pt.interest_over_time()

    try:
        df = _call_with_proxy_rotation(_fetch, hl, proxies)
    except Exception:
        return {}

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


def expand_keyword_alphabet_soup(
    seed: str,
    *,
    max_suggestions: int = 20,
    country: str = "BR",
    use_trends: bool = True,
) -> list[dict]:
    """
    Retorna variações reais de uma Seed Keyword usando Google Trends (gprop=youtube).

    1. related_queries() — termos realmente buscados no YouTube relacionados ao seed
    2. interest_over_time() — Search_Volume_Score (0-100) real para cada termo
    3. Trend calculado comparando recente vs anterior

    Com TRENDS_PROXIES configurado: rotaciona proxies automaticamente em caso de erro.
    Sem proxies: tenta direto (sujeito a 429 em uso intenso no mesmo IP).
    """
    seed = (seed or "").strip()
    if not seed:
        return []

    geo     = GEO_MAP.get(country.upper(), "BR")
    hl      = HL_MAP.get(country.upper(), "pt-BR")
    proxies = _get_proxies()

    # 1) Obter variações via related_queries
    keywords_to_score: list[str] = [seed]

    def _fetch_related(pt):
        pt.build_payload([seed], cat=0, timeframe="today 3-m", geo=geo, gprop="youtube")
        return pt.related_queries()

    related = _call_with_proxy_rotation(_fetch_related, hl, proxies)

    if related and seed in related:
        df_top    = related[seed].get("top")
        df_rising = related[seed].get("rising")
        for df in (df_top, df_rising):
            if df is not None and not df.empty and "query" in df.columns:
                for q in df["query"].dropna().astype(str).tolist():
                    q = q.strip()
                    if q and q.lower() != seed.lower() and q not in keywords_to_score:
                        keywords_to_score.append(q)
                        if len(keywords_to_score) >= max_suggestions:
                            break
            if len(keywords_to_score) >= max_suggestions:
                break

    time.sleep(0.5 if proxies else 1.5)

    # 2) Obter scores em lotes de 5 (limite do Google Trends)
    all_scores: dict[str, tuple[float, str]] = {}
    for i in range(0, len(keywords_to_score), 5):
        batch        = keywords_to_score[i : i + 5]
        batch_scores = _get_trends_scores(batch, geo, hl, proxies)
        all_scores.update(batch_scores)
        if i + 5 < len(keywords_to_score):
            time.sleep(0.5 if proxies else 2)

    # 3) Montar resultado — só keywords com score real do Trends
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
    return results[:max_suggestions]
