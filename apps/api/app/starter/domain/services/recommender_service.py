"""
Serviço de recomendação (ranking por goal) do domínio Starter.
Apenas lógica de ordenação; não acessa cache nem repositórios.
"""
from typing import List, Tuple, Any

# Objetos com score, monetization_score, competition_score, growth_score (duck typing)


def sort_recommendations_by_goal(
    niches: List[Any],
    subniches: List[Any],
    goal: str,
    niche_limit: int = 10,
    subniche_limit: int = 15,
) -> Tuple[List[Any], List[Any]]:
    """
    Ordena nichos e subnichos conforme o objetivo (income, personal, business).
    Retorna cópias fatiadas aos limites.
    """
    niches = list(niches)
    subniches = list(subniches)

    if goal == "income":
        niches.sort(key=lambda x: _get(x, "monetization_score") or 0, reverse=True)
        subniches.sort(key=lambda x: _get(x, "monetization_score") or 0, reverse=True)
    elif goal == "personal":
        niches.sort(key=lambda x: _get(x, "competition_score") or 100)
        subniches.sort(key=lambda x: _get(x, "competition_score") or 100)
    elif goal == "business":
        niches.sort(
            key=lambda x: ((_get(x, "growth_score") or 0) + (_get(x, "monetization_score") or 0)) / 2,
            reverse=True,
        )
        subniches.sort(
            key=lambda x: ((_get(x, "growth_score") or 0) + (_get(x, "monetization_score") or 0)) / 2,
            reverse=True,
        )
    # else: mantém ordem original

    return niches[:niche_limit], subniches[:subniche_limit]


def _get(obj: Any, attr: str) -> Any:
    """Acesso a atributo ou chave (duck typing)."""
    if hasattr(obj, attr):
        return getattr(obj, attr)
    if isinstance(obj, dict):
        return obj.get(attr)
    return None
