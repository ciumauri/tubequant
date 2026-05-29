"""Média de views por vídeo do canal (YouTube Data API statistics)."""

from __future__ import annotations


def channel_avg_views_from_statistics(
    total_view_count: int | None,
    video_count: int | None,
) -> float | None:
    """
    Média histórica do canal: statistics.viewCount / statistics.videoCount.
    É a referência usada na pontuação de outlier (views do vídeo ÷ esta média).
    """
    if video_count is None or video_count <= 0:
        return None
    if total_view_count is None or total_view_count <= 0:
        return None
    return float(total_view_count) / float(video_count)


def outlier_multiplier_vs_channel_avg(
    video_views: int | None,
    channel_avg_views: float | None,
) -> float | None:
    if video_views is None or video_views <= 0:
        return None
    if channel_avg_views is None or channel_avg_views <= 0:
        return None
    return round(float(video_views) / float(channel_avg_views), 1)


def z_score_vs_channel_avg(
    video_views: int | None,
    channel_avg_views: float | None,
    *,
    relative_std: float = 0.35,
) -> float | None:
    """Desvio em unidades de dispersão estimada (média × relative_std)."""
    if video_views is None or video_views <= 0:
        return None
    if channel_avg_views is None or channel_avg_views <= 0:
        return None
    std_est = max(channel_avg_views * relative_std, 1.0)
    return (float(video_views) - float(channel_avg_views)) / std_est
