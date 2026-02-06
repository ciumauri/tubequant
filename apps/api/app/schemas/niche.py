"""Schemas para nichos/categorias."""
from pydantic import BaseModel


class NicheExploreItem(BaseModel):
    """Item de nicho na exploração."""

    id: str
    name: str
    category: str  # igual a name para compatibilidade
    avg_vph: float
    total_channels: int
    total_videos: str  # formatado (ex: 12.4K)
    growth: float  # % crescimento 7d
    saturation: str  # low | medium | high
    trend: list[float]  # sparkline (últimos valores)
    trend_color_var: str  # success | warning | destructive | info
    hot: bool


class NicheExploreResponse(BaseModel):
    """Resposta da exploração de nichos."""

    niches: list[NicheExploreItem]
    total_hot: int
    total_monitored: int
    max_growth: float
