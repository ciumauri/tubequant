from uuid import UUID

from sqlalchemy import select, func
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

    def aggregate_by_category(self, user_id: UUID) -> list[dict]:
        """
        Agrega canais do usuário por categoria (nicho).
        Retorna lista de dicts com: category, avg_vph, total_channels, total_videos, channel_ids.
        """
        stmt = (
            select(
                Channel.category,
                func.avg(Channel.avg_views_baseline).label("avg_vph"),
                func.count(Channel.id).label("total_channels"),
                func.coalesce(func.sum(Channel.video_count), 0).label("total_videos"),
            )
            .where(Channel.user_id == user_id)
            .where(Channel.category.isnot(None))
            .where(Channel.category != "")
            .group_by(Channel.category)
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

    def delete(self, channel: Channel) -> None:
        self.db.delete(channel)
        self.db.commit()
