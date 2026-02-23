"""Repositório de vídeos para listagem e outliers."""
from datetime import datetime

from sqlalchemy import select, func, or_, desc, asc
from sqlalchemy.orm import Session, joinedload

from app.models.video import Video, MetricsHistory


class VideoRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_channel_ids(self, channel_ids: list[str], *, outliers_only: bool = False, min_vph: float | None = None):
        """Lista vídeos dos canais; se outliers_only=True, apenas is_outlier=True.
        Se min_vph fornecido, filtra apenas vídeos com last_vph >= min_vph."""
        stmt = (
            select(Video)
            .where(Video.channel_id.in_(channel_ids))
            .order_by(Video.last_vph.desc().nullslast(), Video.published_at.desc().nullslast())
        )
        if outliers_only:
            stmt = stmt.where(Video.is_outlier == True)
        if min_vph is not None:
            stmt = stmt.where(Video.last_vph >= min_vph)
        return list(self.db.scalars(stmt).all())

    def list_filtered(
        self,
        channel_ids: list[str],
        *,
        outliers_only: bool = False,
        min_vph: float | None = None,
        max_vph: float | None = None,
        is_short: bool | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        search: str | None = None,
        sort_by: str = "last_vph",
        sort_order: str = "desc",
        limit: int = 100,
    ):
        """Lista vídeos com filtros avançados.
        
        Filtros:
        - outliers_only: apenas outliers
        - min_vph/max_vph: faixa de VPH
        - is_short: True para shorts, False para longs
        - date_from/date_to: período de publicação (formato YYYY-MM-DD)
        - search: busca por texto no título
        - sort_by: campo para ordenação (last_vph, total_views, published_at)
        - sort_order: asc ou desc
        - limit: limite de resultados
        """
        if not channel_ids:
            return []
            
        stmt = select(Video).where(Video.channel_id.in_(channel_ids))
        
        # Filtro de outliers
        if outliers_only:
            stmt = stmt.where(Video.is_outlier == True)
        
        # Filtro de VPH
        if min_vph is not None:
            stmt = stmt.where(Video.last_vph >= min_vph)
        if max_vph is not None:
            stmt = stmt.where(Video.last_vph <= max_vph)
        
        # Filtro de tipo de vídeo
        if is_short is not None:
            stmt = stmt.where(Video.is_short == is_short)
        
        # Filtro de data
        if date_from:
            try:
                from_date = datetime.strptime(date_from, "%Y-%m-%d")
                stmt = stmt.where(Video.published_at >= from_date)
            except ValueError:
                pass
        if date_to:
            try:
                to_date = datetime.strptime(date_to, "%Y-%m-%d")
                # Adiciona um dia para incluir o dia todo
                from datetime import timedelta
                to_date = to_date + timedelta(days=1)
                stmt = stmt.where(Video.published_at < to_date)
            except ValueError:
                pass
        
        # Filtro de busca no título
        if search:
            search_pattern = f"%{search}%"
            stmt = stmt.where(Video.title.ilike(search_pattern))
        
        # Ordenação
        sort_column = Video.last_vph
        if sort_by == "total_views":
            sort_column = Video.total_views
        elif sort_by == "published_at":
            sort_column = Video.published_at
        elif sort_by == "title":
            sort_column = Video.title
        
        if sort_order.lower() == "asc":
            stmt = stmt.order_by(asc(sort_column).nullslast())
        else:
            stmt = stmt.order_by(desc(sort_column).nullslast())
        
        # Limite
        stmt = stmt.limit(limit)
        
        return list(self.db.scalars(stmt).all())

    def count_by_channel_ids(self, channel_ids: list[str]) -> int:
        """Total de vídeos nos canais do usuário."""
        if not channel_ids:
            return 0
        stmt = select(func.count()).select_from(Video).where(Video.channel_id.in_(channel_ids))
        return self.db.scalar(stmt) or 0

    def count_outliers_by_channel_ids(self, channel_ids: list[str]) -> int:
        """Total de vídeos outliers nos canais do usuário."""
        if not channel_ids:
            return 0
        stmt = (
            select(func.count())
            .select_from(Video)
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.is_outlier == True)
        )
        return self.db.scalar(stmt) or 0

    def avg_vph_by_channel_ids(self, channel_ids: list[str]) -> float | None:
        """Média de last_vph dos vídeos (apenas onde last_vph não é nulo)."""
        if not channel_ids:
            return None
        stmt = (
            select(func.avg(Video.last_vph))
            .where(Video.channel_id.in_(channel_ids))
            .where(Video.last_vph.isnot(None))
        )
        val = self.db.scalar(stmt)
        return float(val) if val is not None else None

    def count_published_since(self, channel_id: str, since: datetime) -> int:
        """Conta quantos vídeos do canal foram publicados desde a data (ex.: últimos 30 dias)."""
        stmt = (
            select(func.count()).select_from(Video).where(Video.channel_id == channel_id).where(Video.published_at >= since)
        )
        return self.db.execute(stmt).scalar() or 0

    def get_recent_outliers(self, limit: int = 20, days: int = 30):
        """Retorna vídeos outlier recentes (para Starter: exemplos de sucesso)."""
        from datetime import timedelta, timezone
        since = datetime.now(timezone.utc) - timedelta(days=days)
        stmt = (
            select(Video)
            .where(Video.is_outlier == True)
            .where(Video.published_at >= since)
            .order_by(desc(Video.last_vph).nullslast(), desc(Video.published_at))
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, video_id: str) -> Video | None:
        """Retorna um vídeo pelo ID."""
        return self.db.get(Video, video_id)

    def create_or_update(
        self,
        video_id: str,
        channel_id: str,
        *,
        title: str | None = None,
        published_at=None,
        thumbnail_url: str | None = None,
        total_views: int | None = None,
    ) -> Video:
        """Cria ou atualiza um vídeo (para o worker scraper)."""
        video = self.db.get(Video, video_id)
        is_short = "#short" in (title or "").lower() or "shorts" in (title or "").lower()
        if video:
            if title is not None:
                video.title = title
                video.is_short = is_short
            if published_at is not None:
                video.published_at = published_at
            if thumbnail_url is not None:
                video.thumbnail_url = thumbnail_url
            if total_views is not None:
                video.total_views = total_views
            self.db.commit()
            self.db.refresh(video)
            return video
        video = Video(
            id=video_id,
            channel_id=channel_id,
            title=title,
            published_at=published_at,
            thumbnail_url=thumbnail_url,
            total_views=total_views or 0,
            is_short=is_short,
        )
        self.db.add(video)
        self.db.commit()
        self.db.refresh(video)
        return video

    def add_metrics_record(self, video_id: str, view_count: int) -> MetricsHistory:
        """Insere um registro em metrics_history (para o worker scraper)."""
        record = MetricsHistory(video_id=video_id, view_count=view_count)
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_recent_metrics(self, video_id: str, limit: int = 2) -> list[tuple[int, datetime]]:
        """Retorna os últimos registros de metrics_history (view_count, collected_at) ordenados do mais recente. Para cálculo de VPH."""
        stmt = (
            select(MetricsHistory.view_count, MetricsHistory.collected_at)
            .where(MetricsHistory.video_id == video_id)
            .order_by(MetricsHistory.collected_at.desc())
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [(r[0], r[1]) for r in rows]

    def list_videos_with_channel(self):
        """Lista todos os vídeos com channel carregado (para o analyzer)."""
        stmt = select(Video).options(joinedload(Video.channel)).order_by(Video.channel_id, Video.id)
        return list(self.db.scalars(stmt).unique().all())

    def list_videos_with_channel_by_channel_ids(self, channel_ids: list[str]):
        """Lista vídeos dos canais com channel carregado (para o analyzer)."""
        if not channel_ids:
            return []
        stmt = (
            select(Video)
            .options(joinedload(Video.channel))
            .where(Video.channel_id.in_(channel_ids))
            .order_by(Video.channel_id, Video.id)
        )
        return list(self.db.scalars(stmt).unique().all())
