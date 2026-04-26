"""Domain: contrato JSON (DTOs) e validações para geração de vídeo."""

from app.video.domain.video_spec import (
    VideoGenerationConfig,
    parse_video_config,
    Group,
    Scene,
    ImageElement,
    VideoElement,
    ResolutionKind,
    PositionKind,
)

__all__ = [
    "VideoGenerationConfig",
    "parse_video_config",
    "Group",
    "Scene",
    "ImageElement",
    "VideoElement",
    "ResolutionKind",
    "PositionKind",
]
