from sqlalchemy.orm import Session
from sqlalchemy import text, desc, asc, func
from typing import List, Tuple, Optional
from datetime import datetime, timedelta, date
import math

from app.models.channel import Channel, UserChannel, ChannelMetricsSnapshot
from app.schemas.ranking import GradeEnum, GradeFactors, ChannelRankingResponse


class RankingService:
    def __init__(self, db: Session):
        self.db = db

    def calculate_channel_grade(self, channel: Channel, growth_7d: Optional[float] = None, growth_30d: Optional[float] = None) -> dict:
        """Calcula grade do canal baseado em múltiplos fatores."""
        
        # Fator 1: Taxa de Crescimento (40%)
        if growth_30d is not None:
            if growth_30d > 10:
                growth_score = min(100, 80 + (growth_30d - 10) * 2)
            elif growth_30d > 5:
                growth_score = 60 + (growth_30d - 5) * 4
            elif growth_30d > 0:
                growth_score = 40 + growth_30d * 4
            else:
                growth_score = max(0, 40 + growth_30d * 2)
        else:
            growth_score = 50  # Médio se não tiver dados
        
        # Fator 2: Taxa de Engajamento (30%)
        if channel.sub_count and channel.sub_count > 0 and channel.view_count:
            avg_views_per_video = channel.view_count / max(1, channel.video_count or 1)
            engagement_rate = (avg_views_per_video / channel.sub_count) * 100
            
            if engagement_rate > 10:
                engagement_score = min(100, 80 + (engagement_rate - 10) * 2)
            elif engagement_rate > 5:
                engagement_score = 60 + (engagement_rate - 5) * 4
            elif engagement_rate > 2:
                engagement_score = 40 + (engagement_rate - 2) * 6.67
            else:
                engagement_score = engagement_rate * 20
        else:
            engagement_score = 50
        
        # Fator 3: Consistência (20%)
        # Baseado na média de views vs baseline (quanto mais consistente, melhor)
        if channel.avg_views_baseline and channel.view_count and channel.video_count:
            actual_avg_views = channel.view_count / max(1, channel.video_count or 1)
            consistency_ratio = min(2.0, actual_avg_views / max(1, channel.avg_views_baseline))
            
            if consistency_ratio > 1.5:
                consistency_score = 100
            elif consistency_ratio > 1.2:
                consistency_score = 80 + (consistency_ratio - 1.2) * 66.67
            elif consistency_ratio > 0.8:
                consistency_score = 60 + (consistency_ratio - 0.8) * 50
            else:
                consistency_score = max(0, consistency_ratio * 75)
        else:
            consistency_score = 50
        
        # Fator 4: Qualidade/Escala (10%)
        # Baseado no número total de inscritos
        if channel.sub_count:
            if channel.sub_count > 1000000:  # > 1M
                quality_score = min(100, 80 + math.log10(max(1, channel.sub_count / 1000000)) * 10)
            elif channel.sub_count > 100000:  # > 100K
                quality_score = 60 + (channel.sub_count - 100000) / 900000 * 20
            elif channel.sub_count > 10000:  # > 10K
                quality_score = 40 + (channel.sub_count - 10000) / 90000 * 20
            else:
                quality_score = channel.sub_count / 10000 * 40
        else:
            quality_score = 50
        
        # Cálculo final
        final_score = (
            growth_score * 0.4 +
            engagement_score * 0.3 +
            consistency_score * 0.2 +
            quality_score * 0.1
        )
        
        # Converter para grade
        if final_score >= 95:
            grade = GradeEnum.A_PLUS
        elif final_score >= 90:
            grade = GradeEnum.A
        elif final_score >= 85:
            grade = GradeEnum.A_MINUS
        elif final_score >= 80:
            grade = GradeEnum.B_PLUS
        elif final_score >= 75:
            grade = GradeEnum.B
        elif final_score >= 70:
            grade = GradeEnum.B_MINUS
        elif final_score >= 65:
            grade = GradeEnum.C_PLUS
        elif final_score >= 60:
            grade = GradeEnum.C
        elif final_score >= 55:
            grade = GradeEnum.C_MINUS
        elif final_score >= 50:
            grade = GradeEnum.D_PLUS
        elif final_score >= 45:
            grade = GradeEnum.D
        elif final_score >= 40:
            grade = GradeEnum.D_MINUS
        else:
            grade = GradeEnum.F
        
        # Gerar explicação
        explanation = self._generate_grade_explanation(final_score, growth_score, engagement_score, consistency_score, quality_score)
        
        return {
            "grade": grade.value,
            "score": round(final_score, 1),
            "factors": {
                "growth_rate": round(growth_score, 1),
                "engagement_rate": round(engagement_score, 1),
                "consistency": round(consistency_score, 1),
                "quality_score": round(quality_score, 1),
            },
            "explanation": explanation
        }
    
    def _generate_grade_explanation(self, final_score: float, growth: float, engagement: float, consistency: float, quality: float) -> str:
        """Gera explicação detalhada da grade."""
        
        grade_descriptions = {
            GradeEnum.A_PLUS: "Excelente! Canal está no top 1% com desempenho excepcional em todas as métricas.",
            GradeEnum.A: "Ótimo! Canal com desempenho muito acima da média.",
            GradeEnum.A_MINUS: "Muito Bom! Canal com desempenho consistentemente acima da média.",
            GradeEnum.B_PLUS: "Bom! Canal com desempenho sólido e acima da média.",
            GradeEnum.B: "Acima da Média! Canal com bom desempenho geral.",
            GradeEnum.B_MINUS: "Ligeiramente Acima da Média! Canal com desempenho positivo.",
            GradeEnum.C_PLUS: "Médio Superior! Canal com desempenho dentro da média.",
            GradeEnum.C: "Médio! Canal com desempenho padrão para seu tamanho.",
            GradeEnum.C_MINUS: "Médio Inferior! Canal com desempenho ligeiramente abaixo da média.",
            GradeEnum.D_PLUS: "Abaixo da Média! Canal precisa melhorar em algumas áreas.",
            GradeEnum.D: "Fraco! Canal com desempenho abaixo do esperado.",
            GradeEnum.D_MINUS: "Muito Fraco! Canal com desempenho significativamente abaixo.",
            GradeEnum.F: "Crítico! Canal precisa de melhorias urgentes em todas as áreas.",
        }
        
        # Identificar pontos fortes e fracos
        factors = [
            ("Crescimento", growth),
            ("Engajamento", engagement),
            ("Consistência", consistency),
            ("Qualidade", quality)
        ]
        
        factors.sort(key=lambda x: x[1], reverse=True)
        strongest = factors[0][0]
        weakest = factors[3][0]
        
        grade_value = "A+" if final_score >= 95 else (
            "A" if final_score >= 90 else (
                "A-" if final_score >= 85 else (
                    "B+" if final_score >= 80 else (
                        "B" if final_score >= 75 else (
                            "B-" if final_score >= 70 else (
                                "C+" if final_score >= 65 else (
                                    "C" if final_score >= 60 else (
                                        "C-" if final_score >= 55 else (
                                            "D+" if final_score >= 50 else (
                                                "D" if final_score >= 45 else (
                                                    "D-" if final_score >= 40 else "F"
                                                )
                                            )
                                        )
                                    )
                                )
                            )
                        )
                    )
                )
            )
        )
        
        base_desc = grade_descriptions.get(grade_value, "Desempenho padrão.")
        
        return f"{base_desc} Ponto forte: {strongest}. Área a melhorar: {weakest}."
    
    def get_channel_ranking(
        self,
        user_id: str,
        category: Optional[str] = None,
        country: Optional[str] = None,
        min_subscribers: Optional[int] = None,
        max_subscribers: Optional[int] = None,
        sort_by: str = "subscribers",
        order: str = "desc",
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[dict], int]:
        """Busca ranking de canais com filtros. Um resultado por canal (sem duplicados)."""
        # Subquery: um registro por canal com categoria (evita duplicados ao juntar UserChannel)
        uc_subq = (
            self.db.query(
                UserChannel.channel_id,
                func.max(UserChannel.category).label("category"),
            )
            .filter(UserChannel.user_id == user_id)  # FILTRO DE USUÁRIO ADICIONADO
            .group_by(UserChannel.channel_id)
        )
        if category:
            uc_subq = uc_subq.filter(UserChannel.category == category)
        # "Todas" / Global: não exige categoria; qualquer canal rastreado entra
        uc_subq = uc_subq.subquery("uc")

        # Query base: Channel + categoria (uma linha por canal)
        base = (
            self.db.query(
                Channel.id,
                Channel.title,
                Channel.thumbnail_url,
                Channel.sub_count,
                Channel.view_count,
                Channel.video_count,
                Channel.last_updated,
                uc_subq.c.category,
                func.row_number().over(order_by=desc(Channel.sub_count)).label("global_rank"),
            )
            .join(uc_subq, Channel.id == uc_subq.c.channel_id)
        )

        # Filtros de faixa de inscritos
        if min_subscribers is not None:
            base = base.filter(Channel.sub_count >= min_subscribers)
        if max_subscribers is not None:
            base = base.filter(Channel.sub_count <= max_subscribers)

        # Ordenação por crescimento (views ganhas em 7d) quando sort_by == "growth"
        if sort_by == "growth":
            today = date.today()
            past = today - timedelta(days=7)
            snap_t = (
                self.db.query(
                    ChannelMetricsSnapshot.channel_id,
                    ChannelMetricsSnapshot.view_count.label("v_now"),
                )
                .filter(ChannelMetricsSnapshot.snapshot_date == today)
            ).subquery("snap_t")
            snap_p = (
                self.db.query(
                    ChannelMetricsSnapshot.channel_id,
                    ChannelMetricsSnapshot.view_count.label("v_past"),
                )
                .filter(ChannelMetricsSnapshot.snapshot_date == past)
            ).subquery("snap_p")
            growth_subq = (
                self.db.query(
                    snap_t.c.channel_id,
                    (func.coalesce(snap_t.c.v_now, 0) - func.coalesce(snap_p.c.v_past, 0)).label(
                        "views_gained_7d"
                    ),
                )
                .outerjoin(snap_p, snap_t.c.channel_id == snap_p.c.channel_id)
            ).subquery("growth")
            base = base.outerjoin(growth_subq, Channel.id == growth_subq.c.channel_id)
            order_col = func.coalesce(growth_subq.c.views_gained_7d, 0)
        else:
            order_col = None

        if order_col is not None:
            # Já definido para growth
            if order.lower() == "desc":
                base = base.order_by(desc(order_col))
            else:
                base = base.order_by(asc(order_col))
        else:
            if sort_by == "views":
                order_col = Channel.view_count
            elif sort_by == "video_count":
                order_col = Channel.video_count
            elif sort_by == "last_updated":
                order_col = Channel.last_updated
            else:
                order_col = Channel.sub_count
            if order.lower() == "desc":
                base = base.order_by(desc(order_col))
            else:
                base = base.order_by(asc(order_col))

        # Total (mesma base, sem paginação)
        total = base.count()

        # Paginação e execução
        results = base.offset(offset).limit(limit).all()

        # Crescimento real para growth_7d quando temos snapshots (opcional)
        snapshot_repo = None
        try:
            from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
            snapshot_repo = ChannelSnapshotRepository(self.db)
        except Exception:
            pass

        channels = []
        for row in results:
            growth_7d = 0.0
            growth_30d = 0.0
            if snapshot_repo:
                g = snapshot_repo.get_growth_7d(row.id)
                if g:
                    growth_7d = float(g[0])

            channel_obj = Channel(
                id=row.id,
                title=row.title,
                thumbnail_url=row.thumbnail_url,
                sub_count=row.sub_count,
                view_count=row.view_count,
                video_count=row.video_count,
                last_updated=row.last_updated,
            )
            grade_data = self.calculate_channel_grade(channel_obj, growth_7d, growth_30d)
            monthly_earnings = self._estimate_monthly_earnings(row.view_count, row.video_count)

            channels.append({
                "channel_id": row.id,
                "title": row.title or "",
                "thumbnail_url": row.thumbnail_url or "",
                "sub_count": row.sub_count,
                "view_count": row.view_count,
                "video_count": row.video_count,
                "category": row.category,
                "grade": grade_data["grade"],
                "global_rank": row.global_rank,
                "category_rank": None,
                "country_rank": None,
                "growth_7d": growth_7d,
                "growth_30d": growth_30d,
                "estimated_monthly_earnings": monthly_earnings,
                "created_at": row.last_updated.isoformat() if row.last_updated else "",
            })

        return channels, total
    
    def _estimate_monthly_earnings(self, total_views: int, video_count: int) -> Optional[float]:
        """Estima ganhos mensais baseado nas views."""
        if not total_views or not video_count:
            return None
        
        # Estimativa conservadora: $0.5 a $2.50 por 1000 views
        avg_views_per_video = total_views / max(1, video_count)
        monthly_video_estimate = min(30, max(4, avg_views_per_video / 1000))  # Estimativa de vídeos por mês
        
        # RPM (Revenue Per Mille) médio para YouTube
        rpm_low = 0.5
        rpm_high = 2.5
        avg_rpm = (rpm_low + rpm_high) / 2
        
        # Estimativa mensal baseada no total de views
        monthly_views_estimate = avg_views_per_video * monthly_video_estimate
        monthly_earnings = monthly_views_estimate * avg_rpm / 1000
        
        return round(monthly_earnings, 2)
    
    def get_similar_channels(self, channel_id: str, user_id: str, limit: int = 10) -> List[dict]:
        """Busca canais similares baseado em categoria e tamanho."""
        
        # Buscar canal alvo
        target_channel = self.db.query(Channel).filter(Channel.id == channel_id).first()
        if not target_channel:
            return []
        
        # Buscar categoria do canal
        user_channel = self.db.query(UserChannel).filter(
            UserChannel.channel_id == channel_id,
            UserChannel.user_id == user_id  # FILTRO DE USUÁRIO ADICIONADO
        ).first()
        
        if not user_channel or not user_channel.category:
            return []
        
        # Buscar canais similares na mesma categoria
        similar_query = self.db.query(
            Channel.id,
            Channel.title,
            Channel.thumbnail_url,
            Channel.sub_count,
            Channel.view_count,
            Channel.video_count,
            Channel.last_updated,
            UserChannel.category,
            func.abs(Channel.sub_count - target_channel.sub_count).label('size_diff')
        ).join(
            UserChannel, Channel.id == UserChannel.channel_id
        ).filter(
            UserChannel.user_id == user_id,  # FILTRO DE USUÁRIO ADICIONADO
            UserChannel.category == user_channel.category,
            Channel.id != channel_id
        ).order_by('size_diff')
        
        results = similar_query.limit(limit).all()
        
        channels = []
        for row in results:
            channel_obj = Channel(
                id=row.id,
                title=row.title,
                thumbnail_url=row.thumbnail_url,
                sub_count=row.sub_count,
                view_count=row.view_count,
                video_count=row.video_count,
                last_updated=row.last_updated
            )
            grade_data = self.calculate_channel_grade(channel_obj)
            
            channels.append({
                "channel_id": row.id,
                "title": row.title,
                "thumbnail_url": row.thumbnail_url,
                "sub_count": row.sub_count,
                "view_count": row.view_count,
                "video_count": row.video_count,
                "category": row.category,
                "grade": grade_data["grade"],
                "global_rank": None,
                "category_rank": None,
                "country_rank": None,
                "growth_7d": 0.0,
                "growth_30d": 0.0,
                "estimated_monthly_earnings": self._estimate_monthly_earnings(row.view_count, row.video_count),
                "created_at": row.last_updated.isoformat() if row.last_updated else None
            })
        
        return channels
