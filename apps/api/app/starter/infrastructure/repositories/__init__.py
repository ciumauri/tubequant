"""
Repositórios do Starter — camada de infraestrutura.
Re-exporta implementações de app.repositories para centralizar o uso pelo Starter.
Domínio (ScoringEngine, NicheClassifier, etc.) recebe estes repos por injeção;
StarterService e use cases obtêm instâncias daqui.
"""
from app.repositories.niche_repository import (
    NicheRepository,
    SubnicheRepository,
    NicheScoreRepository,
    SubnicheScoreRepository,
    VideoFormatRepository,
    ContentPlanRepository,
    UserProgressRepository,
    UserLaunchRepository,
    UserLaunchProgressRepository,
    UserLaunchStateRepository,
    UserVideoIdeaRepository,
)
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.repositories.user_channel_repository import UserChannelRepository
from app.repositories.cpm_repository import CPMRepository
from app.repositories.user_repository import UserRepository

__all__ = [
    "NicheRepository",
    "SubnicheRepository",
    "NicheScoreRepository",
    "SubnicheScoreRepository",
    "VideoFormatRepository",
    "ContentPlanRepository",
    "UserProgressRepository",
    "UserLaunchRepository",
    "UserLaunchProgressRepository",
    "UserLaunchStateRepository",
    "UserVideoIdeaRepository",
    "ChannelRepository",
    "VideoRepository",
    "UserChannelRepository",
    "CPMRepository",
    "UserRepository",
]
