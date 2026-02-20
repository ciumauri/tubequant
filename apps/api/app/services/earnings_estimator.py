"""
Estimativa de ganhos por views (CPM médio por nicho).
CPM em reais (Brasil); resultado convertido para USD dividindo pela cotação USD_BRL.
"""
from typing import Tuple

from app.core.config import settings

# CPM médio em USD (por 1000 views) por categoria/nicho.
# Intervalo (min, max) para dar faixa de ganhos estimados.
CPM_BY_CATEGORY: dict[str, Tuple[float, float]] = {
    "default": (1.0, 4.0),
    "finanças": (3.0, 8.0),
    "tecnologia": (2.0, 6.0),
    "educação": (1.5, 5.0),
    "gaming": (1.0, 3.0),
    "entretenimento": (0.8, 3.0),
    "lifestyle": (1.0, 4.0),
    "música": (0.5, 2.0),
    "saúde": (2.0, 6.0),
    "notícias": (2.0, 5.0),
    "howto": (1.5, 4.0),
}


def normalize_category(category: str | None) -> str:
    """Retorna chave do dicionário CPM (lowercase, sem acentos)."""
    if not category or not category.strip():
        return "default"
    key = category.strip().lower()
    for k in CPM_BY_CATEGORY:
        if k != "default" and k in key:
            return k
    return "default"


def estimate_earnings(
    view_count: int | None,
    *,
    category: str | None = None,
    monthly_views: int | None = None,
) -> tuple[float, float] | None:
    """
    Estima ganho mensal em USD (min, max) a partir de views.
    - Se monthly_views for passado, usa esse valor (recomendado: views reais do mês ou extrapoladas de 7d).
    - Senão, usa view_count como total acumulado do canal e divide por MESES_LIFETIME (ex.: 60)
      para obter uma média mensal conservadora. Não usar view_count/12: view_count é total
      histórico, não "views do último ano", o que inflaria a estimativa.
    Retorna (min_usd, max_usd) ou None se não houver views.
    """
    if monthly_views is not None:
        if monthly_views <= 0:
            return None
        views_30d = monthly_views
    elif view_count is not None and view_count > 0:
        # Total de views do canal (lifetime). Assumir ~5 anos para média mensal conservadora.
        MESES_LIFETIME = 60
        views_30d = view_count // MESES_LIFETIME
        if views_30d <= 0:
            return None
    else:
        return None
    key = normalize_category(category)
    cpm_min, cpm_max = CPM_BY_CATEGORY.get(key, CPM_BY_CATEGORY["default"])
    # CPM em reais (BRL); converter para USD dividindo pela cotação (ex.: 5.5 BRL/USD)
    min_val = (views_30d / 1000.0) * cpm_min
    max_val = (views_30d / 1000.0) * cpm_max
    rate = getattr(settings, "usd_brl_exchange_rate", None) or 5.0
    if rate <= 0:
        rate = 5.0
    min_usd = min_val / rate
    max_usd = max_val / rate
    return (round(min_usd, 2), round(max_usd, 2))
