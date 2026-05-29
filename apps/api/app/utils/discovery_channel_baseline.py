"""Baseline e Z-score por canal no índice discovery (leave-one-out)."""

from __future__ import annotations

import statistics

# Alinhado a discovery_cache_refresh_service
BASELINE_PEER_LIMIT = 5
MIN_STDDEV = 1e-6
SMALL_SAMPLE_STD_MEAN_RATIO = 0.18
# Multiplicador só com amostra mínima no índice (evita 199x com 1–2 vídeos esparsos do canal).
MIN_LOO_PEERS_FOR_RATIO = 3
MIN_CHANNEL_VIDEOS_IN_INDEX = 4


def loo_baseline_from_peer_views(
    peer_views: list[tuple[str, int]],
    *,
    exclude_video_id: str,
    video_id: str,
) -> tuple[float | None, float | None, int]:
    """
    Média/desvio das views dos *outros* vídeos do canal (exclui o vídeo atual).
    Usa até BASELINE_PEER_LIMIT peers com mais views no índice.
    Retorna (mean, std, n_peers).
    """
    others = sorted(
        [v for vid, v in peer_views if vid != exclude_video_id and v > 0],
        reverse=True,
    )[:BASELINE_PEER_LIMIT]
    if not others:
        return None, None, 0
    mean_v = float(sum(others)) / float(len(others))
    std_v: float | None
    if len(others) >= 2:
        std_v = float(statistics.pstdev(others))
        if len(others) < BASELINE_PEER_LIMIT and mean_v > 0:
            std_v = min(std_v, mean_v * SMALL_SAMPLE_STD_MEAN_RATIO)
    elif mean_v > 0:
        std_v = mean_v * SMALL_SAMPLE_STD_MEAN_RATIO
    else:
        std_v = None
    return mean_v, std_v, len(others)


def z_score_vs_peers(view_count: int | None, peer_views: list[tuple[str, int]], *, video_id: str) -> float | None:
    if view_count is None or view_count <= 0:
        return None
    mean_v, std_v, n = loo_baseline_from_peer_views(peer_views, exclude_video_id=video_id, video_id=video_id)
    if mean_v is None or std_v is None or std_v < MIN_STDDEV or n < 1:
        return None
    return (float(view_count) - mean_v) / std_v


def performance_ratio_vs_channel(
    view_count: int | None,
    peer_views: list[tuple[str, int]],
    *,
    video_id: str,
    subscriber_count: int | None = None,
) -> float | None:
    """Multiplicador: views / média LOO dos peers no índice (mín. 3 peers, 4 vídeos/canal)."""
    del subscriber_count  # views/inscritos distorce canais grandes; não usar fallback
    if view_count is None or view_count <= 0:
        return None
    if len(peer_views) < MIN_CHANNEL_VIDEOS_IN_INDEX:
        return None
    mean_v, _, n = loo_baseline_from_peer_views(peer_views, exclude_video_id=video_id, video_id=video_id)
    if mean_v is not None and mean_v > 0 and n >= MIN_LOO_PEERS_FOR_RATIO:
        return round(float(view_count) / mean_v, 1)
    return None
