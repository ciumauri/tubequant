"""Use case: atualiza snapshots do dia para todos os canais rastreados (job)."""
from sqlalchemy.orm import Session

from app.services.channel_service import ChannelService


class RunUpdateAllSnapshotsUseCase:
    def __init__(self, db: Session):
        self._service = ChannelService(db)

    def execute(self) -> dict:
        return self._service.update_all_snapshots()
