"""Estratégias de render de vídeo (admin / env)."""

from app.video.infrastructure.video_render_strategy import (
    VideoRenderStrategy,
    resolve_video_render_strategy,
)


def test_resolve_local_stock_hybrid_aliases():
    assert resolve_video_render_strategy("local_stock_hybrid") == VideoRenderStrategy.LOCAL_STOCK_HYBRID
    assert resolve_video_render_strategy("stock_hybrid") == VideoRenderStrategy.LOCAL_STOCK_HYBRID
    assert resolve_video_render_strategy("HYBRID") == VideoRenderStrategy.LOCAL_STOCK_HYBRID
