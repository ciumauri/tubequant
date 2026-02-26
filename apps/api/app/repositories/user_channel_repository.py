"""Repositório de vínculos usuário-canal."""
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.models.channel import Channel, UserChannel


class UserChannelRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, user_id: UUID, channel_id: str, category: str | None = None) -> UserChannel:
        link = UserChannel(user_id=user_id, channel_id=channel_id, category=category)
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def remove(self, user_id: UUID, channel_id: str) -> None:
        stmt = select(UserChannel).where(
            UserChannel.user_id == user_id,
            UserChannel.channel_id == channel_id,
        )
        link = self.db.scalar(stmt)
        if link:
            self.db.delete(link)
            self.db.commit()

    def get(self, user_id: UUID, channel_id: str) -> UserChannel | None:
        stmt = select(UserChannel).where(
            UserChannel.user_id == user_id,
            UserChannel.channel_id == channel_id,
        )
        return self.db.scalar(stmt)

    def count_by_user_id(self, user_id: UUID) -> int:
        """Conta canais que o usuário rastreia."""
        stmt = select(func.count()).select_from(UserChannel).where(UserChannel.user_id == user_id)
        return self.db.scalar(stmt) or 0

    def list_channels_by_user_id(
        self, user_id: UUID, limit: int | None = None, offset: int = 0
    ) -> list[tuple[Channel, str | None]]:
        """Lista (Channel, category) dos canais que o usuário rastreia, com paginação opcional."""
        stmt = (
            select(Channel, UserChannel.category)
            .join(UserChannel, UserChannel.channel_id == Channel.id)
            .where(UserChannel.user_id == user_id)
            .order_by(Channel.last_updated.desc().nullslast())
        )
        if offset:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        rows = self.db.execute(stmt).all()
        return [(r[0], r[1]) for r in rows]

    def list_channel_ids_by_user_id(self, user_id: UUID) -> list[str]:
        stmt = select(UserChannel.channel_id).where(UserChannel.user_id == user_id)
        return list(self.db.scalars(stmt).all())

    def update_category(self, user_id: UUID, channel_id: str, category: str | None) -> UserChannel | None:
        link = self.get(user_id, channel_id)
        if not link:
            return None
        link.category = category
        self.db.commit()
        self.db.refresh(link)
        return link

    def exists(self, user_id: UUID, channel_id: str) -> bool:
        return self.get(user_id, channel_id) is not None

    def get_all_with_categories(self) -> list[UserChannel]:
        """Lista todos os vínculos usuário-canal com categorias."""
        stmt = select(UserChannel).where(UserChannel.category.isnot(None))
        return list(self.db.scalars(stmt).all())
