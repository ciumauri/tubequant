"""Repositório de snapshots diários de métricas por canal."""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.channel import ChannelMetricsSnapshot


class ChannelSnapshotRepository:
    def __init__(self, db: Session):
        self.db = db

    def upsert_today(
        self,
        channel_id: str,
        *,
        view_count: int,
        sub_count: int,
        video_count: int | None = None,
    ) -> ChannelMetricsSnapshot:
        """Insere ou atualiza o snapshot de hoje para o canal."""
        today = date.today()
        existing = self.db.execute(
            select(ChannelMetricsSnapshot).where(
                ChannelMetricsSnapshot.channel_id == channel_id,
                ChannelMetricsSnapshot.snapshot_date == today,
            )
        ).scalars().one_or_none()
        if existing:
            existing.view_count = view_count
            existing.sub_count = sub_count
            existing.video_count = video_count
            self.db.commit()
            self.db.refresh(existing)
            return existing
        snapshot = ChannelMetricsSnapshot(
            channel_id=channel_id,
            snapshot_date=today,
            view_count=view_count,
            sub_count=sub_count,
            video_count=video_count,
        )
        self.db.add(snapshot)
        self.db.commit()
        self.db.refresh(snapshot)
        return snapshot

    def get_snapshot(self, channel_id: str, snapshot_date: date) -> ChannelMetricsSnapshot | None:
        """Retorna o snapshot de um canal em uma data, ou None."""
        return self.db.execute(
            select(ChannelMetricsSnapshot).where(
                ChannelMetricsSnapshot.channel_id == channel_id,
                ChannelMetricsSnapshot.snapshot_date == snapshot_date,
            )
        ).scalars().one_or_none()

    def get_growth_7d(
        self,
        channel_id: str,
    ) -> tuple[int, int] | None:
        """
        Retorna (views_gained_7d, subscribers_gained_7d) comparando hoje com 7 dias atrás.
        Retorna None se não houver dados suficientes.
        """
        today = date.today()
        past = today - timedelta(days=7)
        snap_today = self.get_snapshot(channel_id, today)
        snap_past = self.get_snapshot(channel_id, past)
        if not snap_today or not snap_past:
            return None
        views_gained = max(0, snap_today.view_count - snap_past.view_count)
        subs_gained = snap_today.sub_count - snap_past.sub_count  # pode ser negativo
        return (views_gained, subs_gained)

    def get_views_gained_30d(self, channel_id: str) -> int | None:
        """
        Retorna o delta de views nos últimos 30 dias (hoje - 30 dias atrás).
        Usado para estimativa de ganhos baseada em crescimento real.
        Retorna None se não houver snapshots nas duas datas.
        """
        today = date.today()
        past = today - timedelta(days=30)
        snap_today = self.get_snapshot(channel_id, today)
        snap_past = self.get_snapshot(channel_id, past)
        if not snap_today or not snap_past:
            return None
        return max(0, snap_today.view_count - snap_past.view_count)

    def get_history(self, channel_id: str, days: int = 30) -> list[ChannelMetricsSnapshot]:
        """Retorna histórico de snapshots dos últimos N dias para um canal."""
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        stmt = (
            select(ChannelMetricsSnapshot)
            .where(ChannelMetricsSnapshot.channel_id == channel_id)
            .where(ChannelMetricsSnapshot.snapshot_date >= start_date)
            .where(ChannelMetricsSnapshot.snapshot_date <= end_date)
            .order_by(ChannelMetricsSnapshot.snapshot_date.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_timeline_data(
        self, channel_ids: list[str], cutoff_date: datetime
    ) -> list[ChannelMetricsSnapshot]:
        """Retorna todos os snapshots dos canais desde cutoff_date (para timeline)."""
        cutoff = cutoff_date.date() if isinstance(cutoff_date, datetime) else cutoff_date
        if not channel_ids:
            return []
        stmt = (
            select(ChannelMetricsSnapshot)
            .where(ChannelMetricsSnapshot.channel_id.in_(channel_ids))
            .where(ChannelMetricsSnapshot.snapshot_date >= cutoff)
        )
        return list(self.db.scalars(stmt).all())

    def get_recent_snapshots(
        self, channel_id: str, days: int = 7
    ) -> list[ChannelMetricsSnapshot]:
        """Retorna snapshots dos últimos N dias para um canal (ordenado do mais antigo ao mais recente)."""
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        stmt = (
            select(ChannelMetricsSnapshot)
            .where(ChannelMetricsSnapshot.channel_id == channel_id)
            .where(ChannelMetricsSnapshot.snapshot_date >= start_date)
            .where(ChannelMetricsSnapshot.snapshot_date <= end_date)
            .order_by(ChannelMetricsSnapshot.snapshot_date.asc())
        )
        return list(self.db.scalars(stmt).all())
