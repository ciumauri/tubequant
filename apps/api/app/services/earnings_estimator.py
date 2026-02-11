"""
Estimativa de ganhos por views (CPM médio por nicho).
Valores em USD, baseados em médias de mercado (Brasil/mundo).
"""
from typing import Tuple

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
    Se monthly_views for passado, usa esse valor; senão estima como view_count/12.
    Retorna (min_usd, max_usd) ou None se view_count for None/0.
    """
    if view_count is None or view_count <= 0:
        return None
    if monthly_views is not None:
        if monthly_views <= 0:
            return None
        views_30d = monthly_views
    else:
        views_30d = view_count // 12  # aproximação: total/12 meses
    if views_30d <= 0:
        return None
    key = normalize_category(category)
    cpm_min, cpm_max = CPM_BY_CATEGORY.get(key, CPM_BY_CATEGORY["default"])
    min_usd = (views_30d / 1000.0) * cpm_min
    max_usd = (views_30d / 1000.0) * cpm_max
    return (round(min_usd, 2), round(max_usd, 2))
