"""
Wrapper de compatibilidade: delega para o NicheClassifier do domínio Starter.
Use NicheClassifier(niche_repo=..., subniche_repo=...) quando possível.
NicheClassifier(db) ainda é suportado para compatibilidade.
"""
from typing import List, Dict, Tuple, Optional

from sqlalchemy.orm import Session

from app.repositories.niche_repository import NicheRepository, SubnicheRepository
from app.starter.domain.services.classifier_service import NicheClassifier as DomainNicheClassifier


class NicheClassifier:
    """
    Wrapper que aceita Session (db) e delega para o classificador do domínio.
    Para novos códigos, prefira injetar repositórios e usar
    app.starter.domain.services.classifier_service.NicheClassifier diretamente.
    """

    def __init__(self, db: Session):
        self._niche_repo = NicheRepository(db)
        self._subniche_repo = SubnicheRepository(db)
        self._impl = DomainNicheClassifier(
            niche_repo=self._niche_repo,
            subniche_repo=self._subniche_repo,
        )

    def classify_video(self, video) -> Tuple[Optional[int], Optional[int]]:
        return self._impl.classify_video(video)

    def batch_classify_videos(self, videos: List) -> Dict[str, Tuple[Optional[int], Optional[int]]]:
        return self._impl.batch_classify_videos(videos)

    def get_classification_stats(self) -> Dict[str, int]:
        return self._impl.get_classification_stats()
