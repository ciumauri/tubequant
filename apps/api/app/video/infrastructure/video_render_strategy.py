"""Estratégia de renderização de vídeo (administrador via VIDEO_RENDER_STRATEGY)."""

from __future__ import annotations

import logging
from enum import Enum

logger = logging.getLogger(__name__)


class VideoRenderStrategy(str, Enum):
    # local: imagens do JSON (Ken Burns). local_stock: Pexels e Pixabay por cena (ordem aleatória).
    LOCAL = "local"
    LOCAL_STOCK = "local_stock"
    # Mistura por cena: ímpares clipes stock, pares imagens do JSON (ver docs/ESTRATEGIA_CANAIS_DARK_OPERACIONAL.md).
    LOCAL_STOCK_HYBRID = "local_stock_hybrid"
    RUNPOD_SERVERLESS = "runpod_serverless"
    RUNPOD_POD = "runpod_pod"


def resolve_video_render_strategy(raw: str | None) -> VideoRenderStrategy:
    s = (raw or "local").strip().lower()
    aliases: dict[str, VideoRenderStrategy] = {
        "local": VideoRenderStrategy.LOCAL,
        "cpu": VideoRenderStrategy.LOCAL,
        "local_stock": VideoRenderStrategy.LOCAL_STOCK,
        "stock": VideoRenderStrategy.LOCAL_STOCK,
        "local_broll": VideoRenderStrategy.LOCAL_STOCK,
        "celery_stock": VideoRenderStrategy.LOCAL_STOCK,
        "local_stock_hybrid": VideoRenderStrategy.LOCAL_STOCK_HYBRID,
        "stock_hybrid": VideoRenderStrategy.LOCAL_STOCK_HYBRID,
        "hybrid": VideoRenderStrategy.LOCAL_STOCK_HYBRID,
        "local_stock_mixed": VideoRenderStrategy.LOCAL_STOCK_HYBRID,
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
