"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte exclusiva: Google Trends (pytrends) com gprop='youtube'.
- related_queries() → variações que as pessoas realmente buscam
- interest_over_time() → Search_Volume_Score (0-100) real
- Trend calculado: recente vs anterior
"""

from __future__ import annotations

import time

# Mapear país para geo (Google Trends) e hl (idioma)
GEO_MAP = {"BR": "BR", "PT": "PT", "US": "US", "ES": "ES", "MX": "MX", "AR": "AR"}
HL_MAP = {"BR": "pt-BR", "PT": "pt-PT", "US": "en-US", "ES": "es-ES", "MX": "es-MX", "AR": "es-AR"}


def _get_trends_scores(keywords: list[str], geo: str, hl: str) -> dict[str, tuple[float, str]]:
    """
    Busca Search_Volume_Score e Trend para cada keyword via Google Trends.
    Retorna dict: keyword -> (volume_score 0-100, trend: "up"|"down"|"stable")
    """
    from pytrends.request import TrendReq

    if not keywords:
        return {}

    try:
        pytrends = TrendReq(hl=hl, tz=180)
        pytrends.build_payload(
            keywords,
            cat=0,
            timeframe="today 3-m",
            geo=geo,
            gprop="youtube",
        )
        df = pytrends.interest_over_time()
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
            older = float(series.iloc[:mid].mean())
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
    use_trends: bool = True,  # mantido por compatibilidade, sempre True agora
) -> list[dict]:
    """
    Retorna variações reais de uma Seed Keyword usando Google Trends (gprop=youtube).

    1. related_queries() — termos realmente buscados no YouTube relacionados ao seed
    2. interest_over_time() — Search_Volume_Score (0-100) real para cada termo
    3. Trend calculado comparando recente vs anterior

    Sem fallback para autocomplete — dados exclusivamente do Google Trends.
    """
    from pytrends.request import TrendReq

    seed = (seed or "").strip()
    if not seed:
        return []

    geo = GEO_MAP.get(country.upper(), "BR")
    hl = HL_MAP.get(country.upper(), "pt-BR")

    # 1) Obter variações via related_queries — propaga exceções de rate limit
    keywords_to_score: list[str] = [seed]
    pytrends = TrendReq(hl=hl, tz=180)
    pytrends.build_payload(
        [seed],
        cat=0,
        timeframe="today 3-m",
        geo=geo,
        gprop="youtube",
    )
    related = pytrends.related_queries()

    if related and seed in related:
        df_top = related[seed].get("top")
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

    time.sleep(1)

    # 2) Obter scores reais em lotes de 5 (limite do Google Trends)
    all_scores: dict[str, tuple[float, str]] = {}
    for i in range(0, len(keywords_to_score), 5):
        batch = keywords_to_score[i : i + 5]
        batch_scores = _get_trends_scores(batch, geo, hl)
        all_scores.update(batch_scores)
        if i + 5 < len(keywords_to_score):
            time.sleep(2)

    # 3) Montar resultado — só keywords com score real do Trends
    results: list[dict] = []
    for kw in keywords_to_score:
        if kw in all_scores:
            vol, trend = all_scores[kw]
            results.append({
                "keyword": kw,
                "volume_score": int(round(vol)),
                "trend": trend,
            })

    results.sort(key=lambda x: x["volume_score"], reverse=True)
    return results[:max_suggestions]
