"""
Motor A: Keyword Intelligence — Demanda Real de Busca.

Fonte: Google Ads API — KeywordPlanIdeaService.generate_keyword_ideas
- Mesma fonte do Google Keyword Planner (dados reais de volume mensal)
- Gratuito: não exige gasto em ads, apenas conta Google Ads + developer token
- Sem rate limit agressivo

Setup necessário:
1. Conta Google Ads em ads.google.com
2. Developer token em ads.google.com/aw/apicenter
3. OAuth2 credentials no Google Cloud Console
4. refresh_token gerado via fluxo OAuth2
5. Configurar as variáveis no .env (GOOGLE_ADS_*)

Location IDs: https://developers.google.com/google-ads/api/reference/data/geotargets
Language IDs: https://developers.google.com/google-ads/api/data/codes-formats#languages
"""

from __future__ import annotations

import math

# Mapeamento país → (location_id, language_id)
# Location IDs: https://developers.google.com/google-ads/api/reference/data/geotargets
# Language IDs: https://developers.google.com/google-ads/api/data/codes-formats#languages
COUNTRY_MAP: dict[str, tuple[str, str]] = {
    "BR": ("2076", "1014"),   # Brasil / Português
    "PT": ("2620", "1014"),   # Portugal / Português
    "US": ("2840", "1000"),   # EUA / Inglês
    "ES": ("2724", "1003"),   # Espanha / Espanhol
    "MX": ("2484", "1003"),   # México / Espanhol
    "AR": ("2032", "1003"),   # Argentina / Espanhol
}


def _get_settings():
    from app.core.config import settings
    return settings


def _volume_to_score(volume: int, max_volume: int) -> int:
    """
    Normaliza volume mensal real para score 0-100 (escala logarítmica).
    O termo de maior volume recebe 100; os demais escalam proporcionalmente.
    """
    if volume <= 0 or max_volume <= 0:
        return 0
    log_v = math.log10(max(1, volume))
    log_max = math.log10(max(1, max_volume))
    if log_max == 0:
        return 100
    return min(100, max(0, int(round(log_v / log_max * 100))))


def _competition_to_label(competition_value: int) -> str:
    """
    Converte enum KeywordPlanCompetitionLevel para label legível.
    Valores: 0=UNSPECIFIED, 1=UNKNOWN, 2=LOW, 3=MEDIUM, 4=HIGH
    """
    mapping = {0: "UNKNOWN", 1: "UNKNOWN", 2: "LOW", 3: "MEDIUM", 4: "HIGH"}
    return mapping.get(competition_value, "UNKNOWN")


def _build_google_ads_client(settings):
    """
    Cria GoogleAdsClient a partir das variáveis de configuração.
    Lança ValueError se credenciais não estiverem configuradas.
    """
    from google.ads.googleads.client import GoogleAdsClient

    dev_token = settings.google_ads_developer_token
    client_id = settings.google_ads_client_id
    client_secret = settings.google_ads_client_secret
    refresh_token = settings.google_ads_refresh_token
    customer_id = settings.google_ads_login_customer_id

    missing = [
        name for name, val in [
            ("GOOGLE_ADS_DEVELOPER_TOKEN", dev_token),
            ("GOOGLE_ADS_CLIENT_ID", client_id),
            ("GOOGLE_ADS_CLIENT_SECRET", client_secret),
            ("GOOGLE_ADS_REFRESH_TOKEN", refresh_token),
            ("GOOGLE_ADS_LOGIN_CUSTOMER_ID", customer_id),
        ] if not val
    ]
    if missing:
        raise ValueError(
            f"Credenciais Google Ads não configuradas: {', '.join(missing)}. "
            "Consulte .env.example para instruções de setup."
        )

    config = {
        "developer_token": dev_token,
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "login_customer_id": customer_id,
        "use_proto_plus": True,
    }
    return GoogleAdsClient.load_from_dict(config)


def expand_keyword_alphabet_soup(
    seed: str,
    *,
    max_suggestions: int = 20,
    country: str = "BR",
    use_trends: bool = True,  # mantido por compatibilidade
) -> list[dict]:
    """
    Retorna variações long-tail de uma Seed Keyword usando Google Ads Keyword Planner.

    Cada item retornado contém:
    - keyword: str
    - volume_score: int (0-100, normalização log relativa ao maior volume)
    - trend: "up" | "down" | "stable"  (derivado de competition_index como proxy)
    - volume: int (volume mensal médio real)
    - competition_level: "LOW" | "MEDIUM" | "HIGH"
    """
    seed = (seed or "").strip()
    if not seed:
        return []

    settings = _get_settings()
    client = _build_google_ads_client(settings)

    location_id, language_id = COUNTRY_MAP.get(country.upper(), ("2076", "1014"))
    customer_id = settings.google_ads_login_customer_id

    keyword_plan_idea_service = client.get_service("KeywordPlanIdeaService")
    google_ads_service = client.get_service("GoogleAdsService")
    geo_target_service = client.get_service("GeoTargetConstantService")

    language_rn = google_ads_service.language_constant_path(language_id)
    location_rn = geo_target_service.geo_target_constant_path(location_id)

    request = client.get_type("GenerateKeywordIdeasRequest")
    request.customer_id = customer_id
    request.language = language_rn
    request.geo_target_constants.append(location_rn)
    request.include_adult_keywords = False
    request.keyword_plan_network = (
        client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH_AND_PARTNERS
    )
    request.keyword_seed.keywords.extend([seed])

    keyword_ideas = keyword_plan_idea_service.generate_keyword_ideas(request=request)

    raw: list[tuple[str, int, int]] = []
    for idea in keyword_ideas:
        text = (idea.text or "").strip()
        if not text:
            continue
        volume = int(idea.keyword_idea_metrics.avg_monthly_searches or 0)
        competition_value = int(idea.keyword_idea_metrics.competition.value)
        raw.append((text, volume, competition_value))

    if not raw:
        return []

    # Ordenar por volume descendente e limitar
    raw.sort(key=lambda x: x[1], reverse=True)
    raw = raw[:max_suggestions]

    max_volume = raw[0][1] if raw else 1

    results: list[dict] = []
    for text, volume, competition_value in raw:
        competition_label = _competition_to_label(competition_value)

        # Deriva trend a partir do competition_index como proxy de demanda relativa:
        # competition HIGH → termo popular → "up"; LOW → "stable"; sem dados → "stable"
        if competition_label == "HIGH":
            trend = "up"
        elif competition_label == "LOW" and volume > 0:
            trend = "stable"
        else:
            trend = "stable"

        results.append({
            "keyword": text,
            "volume_score": _volume_to_score(volume, max_volume),
            "trend": trend,
            "volume": volume,
            "competition_level": competition_label,
        })

    return results
