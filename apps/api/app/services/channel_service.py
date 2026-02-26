from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.channel import Channel
from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.repositories.user_channel_repository import UserChannelRepository
from app.schemas.channel import ChannelCreate, ChannelUpdate
from app.services.youtube_resolve import get_channel_details, is_channel_id, resolve_handle_to_channel_id
from app.services.youtube_cache_service import YouTubeCacheService


class ChannelService:
    def __init__(self, db: Session):
        self.repo = ChannelRepository(db)
        self.uc_repo = UserChannelRepository(db)
        self.snapshot_repo = ChannelSnapshotRepository(db)
        self.cache_service = YouTubeCacheService(db)

    def _save_snapshot(self, channel_id: str, view_count: int, sub_count: int, video_count: int | None) -> None:
        """Persiste snapshot do dia para crescimento semanal."""
        self.snapshot_repo.upsert_today(
            channel_id,
            view_count=view_count,
            sub_count=sub_count,
            video_count=video_count,
        )

    def add_channel(
        self, user_id: UUID, data: ChannelCreate, youtube_api_key: Optional[str] = None
    ) -> tuple[Channel, str | None]:
        channel_id = data.channel_id.strip()
        if not is_channel_id(channel_id):
            channel_id = resolve_handle_to_channel_id(channel_id, api_key=youtube_api_key)
        if self.uc_repo.exists(user_id, channel_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Você já está rastreando este canal",
            )
        details = self.cache_service.get_or_fetch_channel_data(channel_id, api_key=youtube_api_key)
        if not details or not details.get("title"):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Não foi possível obter os dados do canal (nome, thumbnail). Verifique a API do YouTube e tente novamente.",
            )
        category = (data.category.strip() or None) if data.category else None
        channel = self.repo.get_or_create(
            channel_id,
            title=details.get("title"),
            thumbnail_url=details.get("thumbnail_url"),
            custom_url=details.get("custom_url"),
            sub_count=details.get("sub_count", 0),
            view_count=details.get("view_count"),
            video_count=details.get("video_count"),
        )
        self.uc_repo.add(user_id, channel_id, category)
        vc = details.get("view_count") or 0
        sc = details.get("sub_count") or 0
        self._save_snapshot(channel_id, vc, sc, details.get("video_count"))
        return channel, category

    def list_my_channels(
        self, user_id: UUID, limit: int | None = None, offset: int = 0
    ) -> tuple[list[tuple[Channel, str | None]], int]:
        """Lista canais do usuário com paginação opcional. Retorna (items, total)."""
        total = self.repo.count_by_user_id(user_id)
        items = self.repo.list_by_user_id(user_id, limit=limit, offset=offset)
        return items, total

    def get_channel(self, channel_id: str, user_id: UUID) -> Channel | None:
        if not self.uc_repo.exists(user_id, channel_id):
            return None
        return self.repo.get_by_id(channel_id)

    def update_channel(self, channel_id: str, user_id: UUID, data: ChannelUpdate) -> tuple[Channel, str | None]:
        """Atualiza categoria do vínculo usuário-canal."""
        link = self.uc_repo.get(user_id, channel_id)
        if not link:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        if data.category is not None:
            self.uc_repo.update_category(user_id, channel_id, data.category.strip() or None)
        channel = self.repo.get_by_id(channel_id)
        link = self.uc_repo.get(user_id, channel_id)
        return channel, link.category if link else None

    def remove_channel(self, channel_id: str, user_id: UUID) -> None:
        if not self.uc_repo.exists(user_id, channel_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        self.uc_repo.remove(user_id, channel_id)

    def refresh_channel_metadata(
        self, channel_id: str, user_id: UUID, youtube_api_key: Optional[str] = None
    ) -> tuple[Channel, str | None]:
        """Atualiza título, thumbnail, custom_url e sub_count a partir da YouTube API e salva snapshot."""
        channel = self.get_channel(channel_id, user_id)
        if not channel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canal não encontrado")
        details = self.cache_service.get_or_fetch_channel_data(channel_id, api_key=youtube_api_key)
        channel = self.repo.get_or_create(
            channel_id,
            title=details.get("title"),
            thumbnail_url=details.get("thumbnail_url"),
            custom_url=details.get("custom_url"),
            sub_count=details.get("sub_count", 0),
            view_count=details.get("view_count"),
            video_count=details.get("video_count"),
        )
        vc = details.get("view_count") or 0
        sc = details.get("sub_count") or 0
        self._save_snapshot(channel_id, vc, sc, details.get("video_count"))
        link = self.uc_repo.get(user_id, channel_id)
        return channel, link.category if link else None

    def get_growth_7d(self, channel_id: str) -> tuple[int, int] | None:
        """Retorna (views_gained_7d, subscribers_gained_7d) ou None."""
        return self.snapshot_repo.get_growth_7d(channel_id)

    def update_all_snapshots(self) -> dict[str, int]:
        """
        Atualiza snapshots do dia para todos os canais rastreados (por qualquer usuário).
        Retorna dict com {'updated': count, 'failed': count, 'errors': [list]}.
        """
        channels = self.repo.list_all_tracked()
        updated = 0
        failed = 0
        errors = []
        for channel in channels:
            try:
                details = self.cache_service.get_or_fetch_channel_data(channel.id)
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

    def list_deleted_channels(self, user_id: UUID) -> list[tuple[Channel, str | None]]:
        """Lista canais excluídos/deletados que o usuário rastreava."""
        return self.repo.list_deleted_by_user_id(user_id)

    def get_growth_history(self, channel_id: str, days: int = 30) -> list[dict]:
        """Retorna histórico de crescimento do canal nos últimos N dias."""
        snapshots = self.snapshot_repo.get_history(channel_id, days)
        return [
            {
                "date": s.snapshot_date.isoformat(),
                "view_count": s.view_count,
                "sub_count": s.sub_count,
                "video_count": s.video_count,
            }
            for s in snapshots
        ]

    def get_growth_rankings(self, user_id: UUID, limit: int = 10) -> list[dict]:
        """Retorna rankings de canais com maior crescimento (views e subs em 7d)."""
        channels, _ = self.list_my_channels(user_id)
        rankings = []

        for channel, category in channels:
            growth = self.get_growth_7d(channel.id)
            if growth:
                views_7d, subs_7d = growth
                rankings.append({
                    "channel_id": channel.id,
                    "title": channel.title,
                    "thumbnail_url": channel.thumbnail_url,
                    "category": category,
                    "views_gained_7d": views_7d,
                    "subscribers_gained_7d": subs_7d,
                    "total_views": channel.view_count,
                    "total_subs": channel.sub_count,
                })
        
        # Ordena por views ganhos (maior primeiro)
        rankings.sort(key=lambda x: x["views_gained_7d"], reverse=True)
        return rankings[:limit]
