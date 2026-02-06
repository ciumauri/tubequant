from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.channel import Channel
from app.repositories.channel_repository import ChannelRepository
from app.schemas.channel import ChannelCreate
from app.services.youtube_resolve import is_channel_id, resolve_handle_to_channel_id


class ChannelService:
    def __init__(self, db: Session):
        self.repo = ChannelRepository(db)

    def add_channel(self, user_id: UUID, data: ChannelCreate) -> Channel:
        channel_id = data.channel_id.strip()
        if not is_channel_id(channel_id):
            channel_id = resolve_handle_to_channel_id(channel_id)
        existing = self.repo.get_by_id_and_user(channel_id, user_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Você já está rastreando este canal",
            )
        channel = Channel(id=channel_id, user_id=user_id)
        return self.repo.create(channel)

    def list_my_channels(self, user_id: UUID):
        return self.repo.list_by_user_id(user_id)

    def get_channel(self, channel_id: str, user_id: UUID) -> Channel | None:
        return self.repo.get_by_id_and_user(channel_id, user_id)

    def remove_channel(self, channel_id: str, user_id: UUID) -> None:
        channel = self.repo.get_by_id_and_user(channel_id, user_id)
        if not channel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        self.repo.delete(channel)
