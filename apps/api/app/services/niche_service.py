"""Serviço de nichos/categorias."""
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import select, func, distinct

from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.models.channel import Channel, UserChannel


class NicheService:
    def __init__(self, db: Session):
        self.db = db
        self.channel_repo = ChannelRepository(db)
        self.snapshot_repo = ChannelSnapshotRepository(db)

    def explore(self, user_id: UUID) -> dict:
        """
        Retorna nichos (categorias) reais dos canais do banco.
        Busca todas as categorias únicas dos UserChannels (categorias reais do scrape).
        """
        channel_tuples = self.channel_repo.list_by_user_id(user_id)
        aggregates = self.channel_repo.aggregate_by_category(user_id)

        # Buscar todas as categorias únicas dos UserChannels no banco (categorias reais do scrape)
        stmt = select(distinct(UserChannel.category)).where(UserChannel.category.isnot(None)).where(UserChannel.category != "")
        all_categories_result = self.db.execute(stmt).all()
        all_categories = []
        for row in all_categories_result:
            val = row[0] if hasattr(row, "__getitem__") else getattr(row, "category", None)
            if val and (isinstance(val, str) and val.strip() or val):
                all_categories.append(val.strip() if isinstance(val, str) else str(val))
        
        # Debug para verificar categorias encontradas
        print(f"CATEGORIAS ENCONTRADAS NO BANCO: {all_categories}")
        print(f"TOTAL DE CATEGORIAS: {len(all_categories)}")
        print(f"EXEMPLOS DE CATEGORIAS: {all_categories[:5] if all_categories else 'Nenhuma'}")
        
        # Se não há categorias no UserChannel, busca as categorias dos canais do usuário
        if not all_categories:
            user_categories = list(set([cat for ch, cat in channel_tuples if cat and cat.strip()]))
            all_categories = user_categories
            print(f"Usando categorias do usuário: {user_categories}")
        
        # Se ainda não há categorias, retorna vazio para não mostrar nichos mocados
        if not all_categories:
            print("Nenhuma categoria encontrada, retornando lista vazia")
            return {
                "niches": [],
                "total_hot": 0,
                "total_monitored": 0,
                "max_growth": 0.0,
            }

        # Mapa category -> stats dos canais do usuário
        agg_map = {a["category"]: a for a in aggregates}

        # Canais por categoria (para growth): (Channel, category)
        channels_by_cat: dict[str, list] = {}
        for ch, cat in channel_tuples:
            if cat and cat.strip():
                c = cat.strip()
                if c not in channels_by_cat:
                    channels_by_cat[c] = []
                channels_by_cat[c].append(ch)

        # Growth médio por categoria (views 7d / view_count * 100)
        growth_by_cat: dict[str, float] = {}
        for cat, chs in channels_by_cat.items():
            growths = []
            for ch in chs:
                g = self.snapshot_repo.get_growth_7d(ch.id)
                if g and ch.view_count and ch.view_count > 0:
                    views_gained, _ = g
                    pct = (views_gained / ch.view_count) * 100
                    growths.append(pct)
            growth_by_cat[cat] = sum(growths) / len(growths) if growths else 0.0

        niches_out = []
        seen = set()

        # Nichos com dados do usuário (do UserChannel)
        for a in aggregates:
            cat = a["category"]
            seen.add(cat)
            total_channels = a["total_channels"]
            total_videos_raw = a["total_videos"]
            total_videos_str = self._format_count(total_videos_raw)
            avg_vph = a["avg_vph"]
            growth = growth_by_cat.get(cat, 0.0)
            saturation = self._saturation(total_channels)
            hot = growth >= 20 or avg_vph >= 5000
            trend_color = "success" if growth >= 0 else "destructive"
            trend = self._mock_trend(avg_vph, growth)

            niches_out.append({
                "id": cat.lower().replace(" ", "-"),
                "name": cat,
                "category": cat,
                "avg_vph": round(avg_vph, 0),
                "total_channels": total_channels,
                "total_videos": total_videos_str,
                "growth": round(growth, 1),
                "saturation": saturation,
                "trend": trend,
                "trend_color_var": trend_color,
                "hot": hot,
            })

        # Todas as categorias reais dos UserChannels (sem dados do usuário)
        for cat in all_categories:
            if cat not in seen:
                # Buscar stats agregados desta categoria no banco todo
                stmt = select(
                    func.avg(Channel.avg_views_baseline).label("avg_vph"),
                    func.count(Channel.id).label("total_channels"),
                    func.coalesce(func.sum(Channel.video_count), 0).label("total_videos"),
                ).join(UserChannel, UserChannel.channel_id == Channel.id).where(UserChannel.category == cat)
                
                result = self.db.execute(stmt).first()
                if result is not None:
                    # Acesso por índice (avg_vph, total_channels, total_videos)
                    total_ch = int(result[1]) if hasattr(result, "__getitem__") else int(getattr(result, "total_channels", 0))
                    if total_ch > 0:
                        avg_vph = float(result[0] or 0) if hasattr(result, "__getitem__") else float(getattr(result, "avg_vph", 0) or 0)
                        total_vids = int(result[2] or 0) if hasattr(result, "__getitem__") else int(getattr(result, "total_videos", 0) or 0)
                        niches_out.append({
                            "id": cat.lower().replace(" ", "-"),
                            "name": cat,
                            "category": cat,
                            "avg_vph": round(avg_vph, 0),
                            "total_channels": total_ch,
                            "total_videos": self._format_count(total_vids),
                            "growth": 0.0,
                            "saturation": self._saturation(total_ch),
                            "trend": self._mock_trend(avg_vph, 0),
                            "trend_color_var": "info",
                            "hot": False,
                        })

        # Ordenar: com dados do usuário primeiro (por growth desc), depois categorias do banco
        with_data = [n for n in niches_out if n["total_channels"] > 0]
        without_data = [n for n in niches_out if n["total_channels"] == 0]
        with_data.sort(key=lambda x: (-x["growth"], -x["avg_vph"]))
        without_data.sort(key=lambda x: (-x["avg_vph"]))
        niches_out = with_data + without_data

        total_hot = sum(1 for n in niches_out if n["hot"])
        total_monitored = len(with_data)
        max_growth = max((n["growth"] for n in niches_out), default=0.0)

        return {
            "niches": niches_out,
            "total_hot": total_hot,
            "total_monitored": total_monitored,
            "max_growth": max_growth,
        }

    def _format_count(self, n: int) -> str:
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M"
        if n >= 1_000:
            return f"{n / 1_000:.1f}K"
        return str(n)

    def _saturation(self, channel_count: int) -> str:
        if channel_count < 3:
            return "low"
        if channel_count <= 10:
            return "medium"
        return "high"

    def _mock_trend(self, avg_vph: float, growth: float) -> list[float]:
        """Gera sparkline aproximada a partir de avg_vph e growth."""
        if avg_vph <= 0:
            return [0]
        base = avg_vph * 0.4
        step = (avg_vph - base) / 7
        return [round(base + step * i, 0) for i in range(8)]
