from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.channel import Channel, UserChannel


class ChannelRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, channel_id: str) -> Channel | None:
        return self.db.get(Channel, channel_id)

    def get_or_create(self, channel_id: str, **kwargs) -> Channel:
        channel = self.get_by_id(channel_id)
        if channel:
            for k, v in kwargs.items():
                if hasattr(channel, k) and v is not None:
                    setattr(channel, k, v)
            self.db.commit()
            self.db.refresh(channel)
            return channel
        channel = Channel(id=channel_id, **kwargs)
        self.db.add(channel)
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def count_by_user_id(self, user_id: UUID) -> int:
        """Conta canais que o usuário rastreia."""
        from app.repositories.user_channel_repository import UserChannelRepository
        uc_repo = UserChannelRepository(self.db)
        return uc_repo.count_by_user_id(user_id)

    def list_by_user_id(
        self, user_id: UUID, limit: int | None = None, offset: int = 0
    ) -> list[tuple[Channel, str | None]]:
        """Delega para UserChannelRepository; limit/offset opcionais para paginação."""
        from app.repositories.user_channel_repository import UserChannelRepository
        uc_repo = UserChannelRepository(self.db)
        return uc_repo.list_channels_by_user_id(user_id, limit=limit, offset=offset)

    def list_all_tracked(self) -> list[Channel]:
        """Lista canais que têm pelo menos um usuário rastreando (para workers)."""
        stmt = (
            select(Channel)
            .join(UserChannel, UserChannel.channel_id == Channel.id)
            .distinct()
        )
        return list(self.db.scalars(stmt).all())

    def aggregate_by_category(self, user_id: UUID) -> list[dict]:
        """Agrega canais do usuário por nicho (UserChannel.category). Não confundir com YouTube category. Ver docs/CATEGORIA_VS_NICHO.md."""
        stmt = (
            select(
                UserChannel.category,
                func.avg(Channel.avg_views_baseline).label("avg_vph"),
                func.count(Channel.id).label("total_channels"),
                func.coalesce(func.sum(Channel.video_count), 0).label("total_videos"),
            )
            .join(Channel, Channel.id == UserChannel.channel_id)
            .where(UserChannel.user_id == user_id)
            .where(UserChannel.category.isnot(None))
            .where(UserChannel.category != "")
            .group_by(UserChannel.category)
        )
        rows = self.db.execute(stmt).all()
        return [
            {
                "category": r.category,
                "avg_vph": float(r.avg_vph or 0),
                "total_channels": r.total_channels,
                "total_videos": int(r.total_videos or 0),
            }
            for r in rows
        ]

    def create(self, channel: Channel) -> Channel:
        self.db.add(channel)
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def update(self, channel: Channel) -> Channel:
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def list_deleted_by_user_id(self, user_id: UUID) -> list[tuple[Channel, str | None]]:
        """Lista canais excluídos/deletados que o usuário rastreava."""
        stmt = (
            select(Channel, UserChannel.category)
            .join(UserChannel, UserChannel.channel_id == Channel.id)
            .where(UserChannel.user_id == user_id)
            .where(Channel.is_deleted == True)
        )
        return list(self.db.execute(stmt).all())
