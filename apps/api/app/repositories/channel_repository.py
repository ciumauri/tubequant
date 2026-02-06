from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.channel import Channel


class ChannelRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, channel_id: str) -> Channel | None:
        return self.db.get(Channel, channel_id)

    def get_by_id_and_user(self, channel_id: str, user_id: UUID) -> Channel | None:
        stmt = select(Channel).where(Channel.id == channel_id).where(Channel.user_id == user_id)
        return self.db.scalar(stmt)

    def list_by_user_id(self, user_id: UUID):
        stmt = select(Channel).where(Channel.user_id == user_id).order_by(Channel.last_updated.desc().nullslast())
        return list(self.db.scalars(stmt).all())

    def list_all(self):
        """Lista todos os canais rastreados (para jobs agendados)."""
        stmt = select(Channel)
        return list(self.db.scalars(stmt).all())

    def create(self, channel: Channel) -> Channel:
        self.db.add(channel)
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def update(self, channel: Channel) -> Channel:
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def delete(self, channel: Channel) -> None:
        self.db.delete(channel)
        self.db.commit()
