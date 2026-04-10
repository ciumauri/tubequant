"""Estratégia de renderização de vídeo (administrador via VIDEO_RENDER_STRATEGY)."""

from __future__ import annotations

import logging
from enum import Enum

logger = logging.getLogger(__name__)


class VideoRenderStrategy(str, Enum):
    LOCAL = "local"
    RUNPOD_SERVERLESS = "runpod_serverless"
    RUNPOD_POD = "runpod_pod"


def resolve_video_render_strategy(raw: str | None) -> VideoRenderStrategy:
    s = (raw or "local").strip().lower()
    aliases: dict[str, VideoRenderStrategy] = {
        "local": VideoRenderStrategy.LOCAL,
        "cpu": VideoRenderStrategy.LOCAL,
        "runpod_serverless": VideoRenderStrategy.RUNPOD_SERVERLESS,
        "serverless": VideoRenderStrategy.RUNPOD_SERVERLESS,
        "runpod_gpu_serverless": VideoRenderStrategy.RUNPOD_SERVERLESS,
        "runpod_pod": VideoRenderStrategy.RUNPOD_POD,
        "pod": VideoRenderStrategy.RUNPOD_POD,
        "runpod_gpu_pod": VideoRenderStrategy.RUNPOD_POD,
    }
    if s not in aliases:
        logger.warning("VIDEO_RENDER_STRATEGY desconhecido %r; usando local", raw)
        return VideoRenderStrategy.LOCAL
    return aliases[s]
