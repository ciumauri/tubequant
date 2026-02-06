from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.channel import Channel
from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.schemas.channel import ChannelCreate, ChannelUpdate
from app.services.youtube_resolve import fetch_channel_details, is_channel_id, resolve_handle_to_channel_id


class ChannelService:
    def __init__(self, db: Session):
        self.repo = ChannelRepository(db)
        self.snapshot_repo = ChannelSnapshotRepository(db)

    def _save_snapshot(self, channel_id: str, view_count: int, sub_count: int, video_count: int | None) -> None:
        """Persiste snapshot do dia para crescimento semanal."""
        self.snapshot_repo.upsert_today(
            channel_id,
            view_count=view_count,
            sub_count=sub_count,
            video_count=video_count,
        )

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
        details = fetch_channel_details(channel_id)
        channel = Channel(
            id=channel_id,
            user_id=user_id,
            title=details.get("title"),
            thumbnail_url=details.get("thumbnail_url"),
            custom_url=details.get("custom_url"),
            sub_count=details.get("sub_count", 0),
            view_count=details.get("view_count"),
            video_count=details.get("video_count"),
            category=(data.category.strip() or None) if data.category else None,
        )
        channel = self.repo.create(channel)
        vc = details.get("view_count") or 0
        sc = details.get("sub_count") or 0
        self._save_snapshot(channel_id, vc, sc, details.get("video_count"))
        return channel

    def list_my_channels(self, user_id: UUID):
        return self.repo.list_by_user_id(user_id)

    def get_channel(self, channel_id: str, user_id: UUID) -> Channel | None:
        return self.repo.get_by_id_and_user(channel_id, user_id)

    def update_channel(self, channel_id: str, user_id: UUID, data: ChannelUpdate) -> Channel:
        """Atualiza categoria do canal."""
        channel = self.repo.get_by_id_and_user(channel_id, user_id)
        if not channel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        if data.category is not None:
            channel.category = data.category.strip() or None
        return self.repo.update(channel)

    def remove_channel(self, channel_id: str, user_id: UUID) -> None:
        channel = self.repo.get_by_id_and_user(channel_id, user_id)
        if not channel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        self.repo.delete(channel)

    def refresh_channel_metadata(self, channel_id: str, user_id: UUID) -> Channel:
        """Atualiza título, thumbnail, custom_url e sub_count a partir da YouTube API e salva snapshot."""
        channel = self.repo.get_by_id_and_user(channel_id, user_id)
        if not channel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        details = fetch_channel_details(channel_id)
        channel.title = details.get("title")
        channel.thumbnail_url = details.get("thumbnail_url")
        channel.custom_url = details.get("custom_url")
        channel.sub_count = details.get("sub_count", 0)
        channel.view_count = details.get("view_count")
        channel.video_count = details.get("video_count")
        channel = self.repo.update(channel)
        vc = details.get("view_count") or 0
        sc = details.get("sub_count") or 0
        self._save_snapshot(channel_id, vc, sc, details.get("video_count"))
        return channel

    def get_growth_7d(self, channel_id: str) -> tuple[int, int] | None:
        """Retorna (views_gained_7d, subscribers_gained_7d) ou None."""
        return self.snapshot_repo.get_growth_7d(channel_id)

    def update_all_snapshots(self) -> dict[str, int]:
        """
        Atualiza snapshots do dia para todos os canais rastreados.
        Retorna dict com {'updated': count, 'failed': count, 'errors': [list]}.
        """
        channels = self.repo.list_all()
        updated = 0
        failed = 0
        errors = []
        for channel in channels:
            try:
                details = fetch_channel_details(channel.id)
                vc = details.get("view_count") or 0
                sc = details.get("sub_count") or 0
                vc_count = details.get("video_count")
                # Atualiza também os dados do canal
                channel.view_count = details.get("view_count")
                channel.sub_count = details.get("sub_count", 0)
                channel.video_count = vc_count
                self.repo.update(channel)
                # Salva snapshot
                self._save_snapshot(channel.id, vc, sc, vc_count)
                updated += 1
            except Exception as e:
                failed += 1
                errors.append(f"{channel.id}: {str(e)}")
        return {"updated": updated, "failed": failed, "errors": errors}
