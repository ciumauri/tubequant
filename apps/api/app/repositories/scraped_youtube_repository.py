"""Repository para vídeos raspados do YouTube."""

from sqlalchemy import select, desc, asc, distinct, or_
from sqlalchemy.orm import Session

from app.models.scraped_youtube_video import ScrapedYouTubeVideo
from app.utils.view_count_parser import parse_view_count_text


class ScrapedYouTubeRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_many(
        self,
        items: list[dict],
        source: str = "search",
        country: str | None = None,
        niche_id: int | None = None,
        subniche_id: int | None = None,
    ) -> int:
        """Insere vários vídeos raspados. items: dicts com video_id, title, view_count_text, channel_title, thumbnail_url."""
        count = 0
        for it in items:
            video_id = (it.get("video_id") or "").strip()
            if not video_id:
                continue
            vct = it.get("view_count_text")
            view_count = parse_view_count_text(vct) if vct else it.get("view_count")
            row = ScrapedYouTubeVideo(
                video_id=video_id,
                title=it.get("title"),
                view_count_text=vct,
                view_count=view_count,
                channel_title=it.get("channel_title"),
                channel_id=it.get("channel_id"),
                channel_sub_count=it.get("channel_sub_count"),
                thumbnail_url=(it.get("thumbnail_url") or "").strip() or None,
                source=source,
                country=country,
                niche_id=niche_id,
                subniche_id=subniche_id,
            )
            self.db.add(row)
            count += 1
        if count:
            self.db.commit()
        return count

    def list_recent(
        self,
        limit: int = 80,
        niche: str | None = None,
        subniche: str | None = None,
        country: str | None = None,
        search: str | None = None,
        sort: str = "recent",
    ) -> list[ScrapedYouTubeVideo]:
        """Lista vídeos raspados. Filtros: niche, subniche, country, search (título/canal). sort: recent | title."""
        stmt = select(ScrapedYouTubeVideo)
        
        # Se subniche for especificado, usa ele (mais específico)
        if subniche and subniche.strip():
            stmt = stmt.where(ScrapedYouTubeVideo.source == subniche.strip())
        # Senão, se niche for especificado, usa ele
        elif niche and niche.strip():
            stmt = stmt.where(ScrapedYouTubeVideo.source == niche.strip())
        if country and country.strip():
            stmt = stmt.where(ScrapedYouTubeVideo.country == country.strip().upper()[:2])
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ScrapedYouTubeVideo.title.ilike(term),
                    ScrapedYouTubeVideo.channel_title.ilike(term),
                )
            )
        if sort == "title":
            stmt = stmt.order_by(asc(ScrapedYouTubeVideo.title))
        else:
            stmt = stmt.order_by(desc(ScrapedYouTubeVideo.scraped_at))
        stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_distinct_countries(self) -> list[str]:
        """Lista códigos de país que existem nos vídeos raspados."""
        stmt = (
            select(distinct(ScrapedYouTubeVideo.country))
            .where(
                ScrapedYouTubeVideo.country.isnot(None),
                ScrapedYouTubeVideo.country != "",
            )
            .order_by(ScrapedYouTubeVideo.country)
        )
        return [r for r in self.db.scalars(stmt).all() if r]

    def list_distinct_sources(self) -> list[str]:
        """Lista sources (nichos/subnichos) distintos para filtro."""
        stmt = (
            select(distinct(ScrapedYouTubeVideo.source))
            .where(
                ScrapedYouTubeVideo.source.isnot(None),
                ScrapedYouTubeVideo.source != "",
            )
            .order_by(ScrapedYouTubeVideo.source)
        )
        return [r for r in self.db.scalars(stmt).all() if r]

    def list_sources_with_counts(self) -> list[tuple[str, int]]:
        """Lista sources (nichos) extraídos do scraper com contagem de vídeos. (source, count)."""
        from sqlalchemy import func
        stmt = (
            select(ScrapedYouTubeVideo.source, func.count(ScrapedYouTubeVideo.id).label("cnt"))
            .where(
                ScrapedYouTubeVideo.source.isnot(None),
                ScrapedYouTubeVideo.source != "",
            )
            .group_by(ScrapedYouTubeVideo.source)
            .order_by(func.count(ScrapedYouTubeVideo.id).desc())
        )
        return [(row.source, row.cnt) for row in self.db.execute(stmt).all()]
