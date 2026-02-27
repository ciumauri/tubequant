"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte: RapidAPI google-keyword-insight1
- /keysuggest/ → variações long-tail com volume de busca mensal real, competition e trend
- Sem rate limit agressivo, sem pytrends, sem fallback necessário

Volume Score (0-100): normalização logarítmica relativa ao maior volume do resultado.
Trend: percentual de variação — > 5% → up, < -5% → down, entre → stable.
"""

from __future__ import annotations

import http.client
import json
import math
import os

RAPIDAPI_HOST = "google-keyword-insight1.p.rapidapi.com"

LANG_MAP: dict[str, str] = {
    "BR": "pt",
    "PT": "pt",
    "US": "en",
    "ES": "es",
    "MX": "es",
    "AR": "es",
}


def _get_rapidapi_key() -> str:
    """Lê a chave RapidAPI do settings ou variável de ambiente."""
    try:
        from app.core.config import settings
        key = settings.rapidapi_key
    except Exception:
        key = ""
    return key or os.environ.get("RAPIDAPI_KEY", "")


def _volume_to_score(volume: int, max_volume: int) -> int:
    """
    Normaliza volume mensal de busca (inteiro) para score 0-100 via escala logarítmica.
    O termo de maior volume recebe 100; os demais escalam proporcionalmente.
    """
    if volume <= 0:
        return 0
    if max_volume <= 0:
        return 0
    log_v = math.log10(max(1, volume))
    log_max = math.log10(max(1, max_volume))
    if log_max == 0:
        return 100
    return min(100, max(0, int(round(log_v / log_max * 100))))


def _trend_from_pct(pct: float) -> str:
    """Converte variação percentual da API em label: up / down / stable."""
    if pct > 5:
        return "up"
    if pct < -5:
        return "down"
    return "stable"


def expand_keyword_alphabet_soup(
    seed: str,
    *,
    max_suggestions: int = 20,
    country: str = "BR",
    use_trends: bool = True,  # mantido por compatibilidade
) -> list[dict]:
    """
    Retorna variações long-tail de uma Seed Keyword usando Google Keyword Insight (RapidAPI).

    Cada item retornado contém:
    - keyword: str
    - volume_score: int (0-100, normalização log relativa ao maior volume)
    - trend: "up" | "down" | "stable"
    - volume: int (volume mensal real, para referência)
    - competition_level: "LOW" | "MEDIUM" | "HIGH"
    """
    seed = (seed or "").strip()
    if not seed:
        return []

    api_key = _get_rapidapi_key()
    if not api_key:
        raise ValueError("RAPIDAPI_KEY não configurada. Adicione ao .env ou settings.")

    lang_code = LANG_MAP.get(country.upper(), "pt")
    country_code = country.upper()

    conn = http.client.HTTPSConnection(RAPIDAPI_HOST, timeout=30)
    path = (
        f"/keysuggest/"
        f"?keyword={_url_encode(seed)}"
        f"&country_code={country_code}"
        f"&lang_code={lang_code}"
    )
    headers = {
        "x-rapidapi-key": api_key,
        "x-rapidapi-host": RAPIDAPI_HOST,
    }

    conn.request("GET", path, headers=headers)
    res = conn.getresponse()
    raw = res.read()
    conn.close()

    if res.status != 200:
        raise RuntimeError(
            f"RapidAPI retornou HTTP {res.status}: {raw.decode('utf-8', errors='replace')[:200]}"
        )

    data: list[dict] = json.loads(raw.decode("utf-8"))

    if not data:
        return []

    # Ordenar por volume desc e limitar
    data.sort(key=lambda x: x.get("volume", 0), reverse=True)
    data = data[: max_suggestions]

    max_volume = data[0].get("volume", 1) if data else 1

    results: list[dict] = []
    for item in data:
        kw = (item.get("text") or "").strip()
        if not kw:
            continue
        volume = int(item.get("volume", 0))
        trend_pct = float(item.get("trend", 0))
        competition = item.get("competition_level", "")

        results.append(
            {
                "keyword": kw,
                "volume_score": _volume_to_score(volume, max_volume),
                "trend": _trend_from_pct(trend_pct),
                "volume": volume,
                "competition_level": competition,
            }
        )

    return results


def _url_encode(text: str) -> str:
    """Encode simples para query string."""
    from urllib.parse import quote
    return quote(text, safe="")
