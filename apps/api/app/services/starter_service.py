"""Serviço principal do Starter AI - recomendações e scoring."""
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.niche_repository import (
    NicheRepository, SubnicheRepository, NicheScoreRepository,
    SubnicheScoreRepository, VideoFormatRepository,
    ContentPlanRepository, UserProgressRepository
)
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress
from app.models.user import User
from app.schemas.starter import (
    NicheWithScore, SubnicheWithScore, VideoFormat,
    RecommendationRequest, RecommendationResponse,
    ContentPlanGenerationRequest, ContentPlanGenerationResponse,
    ProgressUpdateRequest, ProgressUpdateResponse,
    NichesResponse, SubnichesResponse, VideoFormatsResponse, ContentPlansResponse,
    ContentPlan as ContentPlanSchema,
)
from app.services.niche_classifier import NicheClassifier
from app.services.cache_service import CacheService, StarterCacheService
from app.services.hybrid_llm_service import HybridLLMService

logger = logging.getLogger(__name__)


class ScoringEngine:
    """Motor de cálculo de scores de oportunidade para nichos e subnichos."""
    
    def __init__(self, db: Session):
        self.db = db
        self.channel_repo = ChannelRepository(db)
        self.video_repo = VideoRepository(db)
        self.niche_repo = NicheRepository(db)
        self.subniche_repo = SubnicheRepository(db)
        self.niche_score_repo = NicheScoreRepository(db)
        self.subniche_score_repo = SubnicheScoreRepository(db)

    def calculate_niche_score(self, niche_id: int) -> float:
        """
        Calcula score de oportunidade para um nicho.
        
        Fórmula: OpportunityScore = (GrowthScore * 0.35) + (OutlierRateScore * 0.25) + 
                   (MonetizationScore * 0.25) + (LowCompetitionScore * 0.15)
        """
        growth_score = self._calculate_growth_score(niche_id)
        outlier_score = self._calculate_outlier_score(niche_id)
        monetization_score = self._calculate_monetization_score(niche_id)
        competition_score = self._calculate_competition_score(niche_id)
        
        # Inverter competition score (menor competição = maior score)
        competition_score_normalized = 100 - competition_score
        
        final_score = (
            growth_score * 0.35 +
            outlier_score * 0.25 +
            monetization_score * 0.25 +
            competition_score_normalized * 0.15
        )
        
        return min(100, max(0, final_score))

    def _calculate_growth_score(self, niche_id: int) -> float:
        """Score baseado no crescimento médio dos canais do nicho."""
        try:
            # Buscar canais do nicho através de UserChannel categories
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            if len(niche_channels) < 3:
                return 30.0  # Score baixo para nichos com poucos canais
            
            # Calcular crescimento médio baseado em subs/views
            total_growth_score = 0
            valid_channels = 0
            
            for channel in niche_channels:
                # Crescimento baseado em view_count e subscriber_count
                if channel.view_count and channel.sub_count:
                    # Score simples: (views/100k + subs/10k) * 10
                    views_score = min(50, (channel.view_count / 100000) * 10)
                    subs_score = min(50, (channel.sub_count / 10000) * 10)
                    channel_growth = views_score + subs_score
                    total_growth_score += channel_growth
                    valid_channels += 1
            
            if valid_channels == 0:
                return 30.0
            
            avg_growth = total_growth_score / valid_channels
            return min(100, max(0, avg_growth))
            
        except Exception as e:
            logger.error(f"Error calculating growth score for niche {niche_id}: {e}")
            return 50.0

    def _calculate_outlier_score(self, niche_id: int) -> float:
        """Score baseado na taxa de vídeos outliers no nicho."""
        try:
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            if len(niche_channels) == 0:
                return 20.0
            
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            
            if len(videos) < 10:
                return 25.0  # Score baixo para nichos com poucos vídeos
            
            outlier_count = len([v for v in videos if v.is_outlier])
            outlier_rate = (outlier_count / len(videos)) * 100
            
            # Score base: taxa de outliers * 2 (max 100)
            # Nichos com 10-30% de outliers têm melhor score
            if 10 <= outlier_rate <= 30:
                return min(100, outlier_rate * 3)
            elif outlier_rate < 10:
                return min(100, outlier_rate * 2)
            else:  # > 30%
                return min(100, 90 - (outlier_rate - 30))
                
        except Exception as e:
            logger.error(f"Error calculating outlier score for niche {niche_id}: {e}")
            return 40.0

    def _calculate_monetization_score(self, niche_id: int) -> float:
        """Score baseado no potencial de monetização (CPM * views)."""
        try:
            from app.repositories.user_channel_repository import UserChannelRepository
            from app.repositories.cpm_config_repository import CpmConfigRepository
            
            uc_repo = UserChannelRepository(self.db)
            cpm_repo = CpmConfigRepository(self.db)
            
            user_channels = uc_repo.get_all_with_categories()
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            if len(niche_channels) == 0:
                return 30.0
            
            # Obter CPM médio para o nicho (usar Brasil como padrão)
            try:
                cpm_config = cpm_repo.get_by_country("BR")
                base_cpm = cpm_config.cpm if cpm_config else 2.0  # Default $2.00
            except:
                base_cpm = 2.0
            
            # Calcular potencial baseado em views médias
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            
            if len(videos) == 0:
                return 30.0
            
            # Calcular views médias por vídeo
            total_views = sum([v.total_views or 0 for v in videos])
            avg_views_per_video = total_views / len(videos)
            
            # Score: baseado em potencial de earnings por vídeo
            # (avg_views / 1000) * CPM * 10
            potential_earnings_per_video = (avg_views_per_video / 1000) * base_cpm
            
            # Normalizar para 0-100
            if potential_earnings_per_video >= 100:  # $100+ por vídeo
                return 95.0
            elif potential_earnings_per_video >= 50:  # $50-100
                return 80.0
            elif potential_earnings_per_video >= 20:  # $20-50
                return 65.0
            elif potential_earnings_per_video >= 10:  # $10-20
                return 50.0
            elif potential_earnings_per_video >= 5:   # $5-10
                return 35.0
            else:
                return 20.0
                
        except Exception as e:
            logger.error(f"Error calculating monetization score for niche {niche_id}: {e}")
            return 50.0

    def _calculate_competition_score(self, niche_id: int) -> float:
        """Score de competição (0-100, onde 100 é alta competição)."""
        try:
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            # Fatores de competição
            channel_count = len(niche_channels)
            
            if channel_count == 0:
                return 10.0  # Baixa competição (sem canais)
            
            # Calcular densidade de conteúdo
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            video_count = len(videos)
            
            # Score baseado em número de canais e densidade de vídeos
            # Mais canais = mais competição
            if channel_count >= 50:
                channel_score = 80.0
            elif channel_count >= 20:
                channel_score = 60.0
            elif channel_count >= 10:
                channel_score = 40.0
            elif channel_count >= 5:
                channel_score = 25.0
            else:
                channel_score = 15.0
            
            # Ajustar baseado na densidade de vídeos
            if video_count >= 1000:
                density_bonus = 15.0
            elif video_count >= 500:
                density_bonus = 10.0
            elif video_count >= 100:
                density_bonus = 5.0
            else:
                density_bonus = 0.0
            
            competition_score = min(100, channel_score + density_bonus)
            return competition_score
            
        except Exception as e:
            logger.error(f"Error calculating competition score for niche {niche_id}: {e}")
            return 50.0
    
    def _category_matches_niche(self, category: str, niche_id: int) -> bool:
        """Verifica se a categoria do canal corresponde ao niche_id."""
        try:
            niche = self.niche_repo.get_by_id(niche_id)
            if not niche:
                return False
            
            # Matching simples por nome e categoria
            category_lower = category.lower()
            niche_name_lower = niche.name.lower()
            niche_category_lower = (niche.category or "").lower()
            
            # Verificar correspondências
            return (
                category_lower == niche_name_lower or
                category_lower == niche_category_lower or
                niche_name_lower in category_lower or
                category_lower in niche_name_lower
            )
        except:
            return False

    def calculate_subniche_score(self, subniche_id: int) -> float:
        """Calcula score de oportunidade para um subnicho."""
        # Similar ao niche score mas mais específico
        growth_score = self._calculate_subniche_growth_score(subniche_id)
        outlier_score = self._calculate_subniche_outlier_score(subniche_id)
        monetization_score = self._calculate_subniche_monetization_score(subniche_id)
        competition_score = self._calculate_subniche_competition_score(subniche_id)
        
        competition_score_normalized = 100 - competition_score
        
        final_score = (
            growth_score * 0.35 +
            outlier_score * 0.25 +
            monetization_score * 0.25 +
            competition_score_normalized * 0.15
        )
        
        return min(100, max(0, final_score))

    def _calculate_subniche_growth_score(self, subniche_id: int) -> float:
        """Score de crescimento para subnicho (mais específico que nicho)."""
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 25.0
            
            # Usar lógica similar ao nicho mas mais focada
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            # Filtrar canais que correspondem ao subnicho
            subniche_channels = [uc.channel for uc in user_channels if uc.category and 
                               self._category_matches_subniche(uc.category, subniche_id)]
            
            if len(subniche_channels) < 2:
                return 25.0  # Score baixo para subnichos com poucos canais
            
            # Calcular crescimento (similar ao nicho mas mais conservador)
            total_growth_score = 0
            valid_channels = 0
            
            for channel in subniche_channels:
                if channel.view_count and channel.sub_count:
                    # Score mais conservador para subnichos
                    views_score = min(40, (channel.view_count / 150000) * 8)
                    subs_score = min(40, (channel.sub_count / 15000) * 8)
                    channel_growth = views_score + subs_score
                    total_growth_score += channel_growth
                    valid_channels += 1
            
            if valid_channels == 0:
                return 25.0
            
            avg_growth = total_growth_score / valid_channels
            return min(100, max(0, avg_growth))
            
        except Exception as e:
            logger.error(f"Error calculating subniche growth score for {subniche_id}: {e}")
            return 45.0

    def _calculate_subniche_outlier_score(self, subniche_id: int) -> float:
        """Score de outliers para subnicho."""
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 20.0
            
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            subniche_channels = [uc.channel for uc in user_channels if uc.category and 
                               self._category_matches_subniche(uc.category, subniche_id)]
            
            if len(subniche_channels) == 0:
                return 15.0
            
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            
            if len(videos) < 5:
                return 20.0  # Score baixo para subnichos com poucos vídeos
            
            outlier_count = len([v for v in videos if v.is_outlier])
            outlier_rate = (outlier_count / len(videos)) * 100
            
            # Subnichos com taxas mais altas de outliers tendem a ser melhores
            # Faixa ideal: 15-35%
            if 15 <= outlier_rate <= 35:
                return min(100, outlier_rate * 2.5)
            elif outlier_rate < 15:
                return min(100, outlier_rate * 2)
            else:  # > 35%
                return min(100, 85 - (outlier_rate - 35))
                
        except Exception as e:
            logger.error(f"Error calculating subniche outlier score for {subniche_id}: {e}")
            return 40.0

    def _calculate_subniche_monetization_score(self, subniche_id: int) -> float:
        """Score de monetização para subnicho."""
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 25.0
            
            from app.repositories.user_channel_repository import UserChannelRepository
            from app.repositories.cpm_config_repository import CpmConfigRepository
            
            uc_repo = UserChannelRepository(self.db)
            cpm_repo = CpmConfigRepository(self.db)
            
            subniche_channels = [uc.channel for uc in user_channels if uc.category and 
                               self._category_matches_subniche(uc.category, subniche_id)]
            
            if len(subniche_channels) == 0:
                return 20.0
            
            # CPM (usar Brasil como padrão)
            try:
                cpm_config = cpm_repo.get_by_country("BR")
                base_cpm = cpm_config.cpm if cpm_config else 2.0
            except:
                base_cpm = 2.0
            
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            
            if len(videos) == 0:
                return 20.0
            
            # Calcular views médias por vídeo
            total_views = sum([v.total_views or 0 for v in videos])
            avg_views_per_video = total_views / len(videos)
            
            # Potencial de earnings (subnichos geralmente têm CPM mais alto)
            potential_earnings_per_video = (avg_views_per_video / 1000) * base_cpm * 1.2
            
            # Normalizar para 0-100 (thresholds mais baixos para subnichos)
            if potential_earnings_per_video >= 50:   # $50+ por vídeo
                return 90.0
            elif potential_earnings_per_video >= 25:  # $25-50
                return 75.0
            elif potential_earnings_per_video >= 15:  # $15-25
                return 60.0
            elif potential_earnings_per_video >= 8:   # $8-15
                return 45.0
            elif potential_earnings_per_video >= 4:   # $4-8
                return 30.0
            else:
                return 18.0
                
        except Exception as e:
            logger.error(f"Error calculating subniche monetization score for {subniche_id}: {e}")
            return 55.0

    def _calculate_subniche_competition_score(self, subniche_id: int) -> float:
        """Score de competição para subnicho."""
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 15.0
            
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            subniche_channels = [uc.channel for uc in user_channels if uc.category and 
                               self._category_matches_subniche(uc.category, subniche_id)]
            
            channel_count = len(subniche_channels)
            
            if channel_count == 0:
                return 5.0  # Muito baixa competição
            
            # Calcular densidade de conteúdo
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            video_count = len(videos)
            
            # Score mais granulado para subnichos
            if channel_count >= 30:
                channel_score = 70.0
            elif channel_count >= 15:
                channel_score = 55.0
            elif channel_count >= 8:
                channel_score = 40.0
            elif channel_count >= 4:
                channel_score = 25.0
            elif channel_count >= 2:
                channel_score = 15.0
            else:
                channel_score = 8.0
            
            # Ajustar baseado na densidade de vídeos
            if video_count >= 500:
                density_bonus = 12.0
            elif video_count >= 200:
                density_bonus = 8.0
            elif video_count >= 50:
                density_bonus = 4.0
            else:
                density_bonus = 0.0
            
            competition_score = min(100, channel_score + density_bonus)
            return competition_score
            
        except Exception as e:
            logger.error(f"Error calculating subniche competition score for {subniche_id}: {e}")
            return 40.0
    
    def _category_matches_subniche(self, category: str, subniche_id: int) -> bool:
        """Verifica se a categoria do canal corresponde ao subniche_id."""
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return False
            
            category_lower = category.lower()
            subniche_name_lower = subniche.name.lower()
            
            # Matching mais específico para subnichos
            return (
                category_lower == subniche_name_lower or
                subniche_name_lower in category_lower or
                category_lower in subniche_name_lower
            )
        except:
            return False


class StarterService:
    """Serviço principal do Starter AI."""
    
    def __init__(self, db: Session, redis_client=None, encryption_key: str = None):
        self.db = db
        self.scoring_engine = ScoringEngine(db)
        self.niche_classifier = NicheClassifier(db)
        
        # Cache
        if redis_client:
            from app.services.cache_service import CacheService
            cache_service = CacheService(redis_client)
        else:
            cache_service = None
            
        self.cache = StarterCacheService(cache_service)
        
        # Inicializar serviço LLM híbrido
        from app.core.config import settings
        key = encryption_key or settings.encryption_key or "default-encryption-key-change-in-production"
        self.llm_service = HybridLLMService(db, key)
        
        self.niche_repo = NicheRepository(db)
        self.subniche_repo = SubnicheRepository(db)
        self.niche_score_repo = NicheScoreRepository(db)
        self.subniche_score_repo = SubnicheScoreRepository(db)
        self.video_format_repo = VideoFormatRepository(db)
        self.content_plan_repo = ContentPlanRepository(db)
        self.progress_repo = UserProgressRepository(db)

    def get_recommendations(self, goal: str, country: Optional[str] = None, 
                           time_available_hours: Optional[int] = None) -> Tuple[List[NicheWithScore], List[SubnicheWithScore]]:
        """
        Retorna nichos e subnichos recomendados baseado nos filtros.
        """
        country = country or "BR"
        
        # Tentar obter do cache primeiro
        cached_recommendations = self.cache.get_recommendations(goal, country, time_available_hours)
        if cached_recommendations:
            logger.info(f"Cache hit for recommendations: goal={goal}, country={country}")
            return cached_recommendations["niches"], cached_recommendations["subniches"]
        
        logger.info(f"Cache miss for recommendations: goal={goal}, country={country}")
        
        # Obter nichos com scores
        niche_scores = self.niche_score_repo.get_top_niches(limit=20)
        niches_with_score = []

        for score in niche_scores:
            niche = self.niche_repo.get_by_id(score.niche_id)
            if niche:
                niche_with_score = NicheWithScore(
                    id=niche.id,
                    name=niche.name,
                    category=niche.category,
                    description=niche.description,
                    created_at=niche.created_at,
                    score=score.score,
                    competition_score=score.competition_score,
                    growth_score=score.growth_score,
                    monetization_score=score.monetization_score,
                    outlier_rate=score.outlier_rate,
                    avg_vph=score.avg_vph,
                    score_calculated_at=score.calculated_at
                )
                niches_with_score.append(niche_with_score)

        # Fallback para usuário leigo: se não há scores (seed não rodou), retorna nichos cadastrados sem score
        if not niches_with_score:
            all_niches = self.niche_repo.get_all()[:10]
            for niche in all_niches:
                niches_with_score.append(NicheWithScore(
                    id=niche.id,
                    name=niche.name,
                    category=niche.category,
                    description=niche.description,
                    created_at=niche.created_at,
                    score=None,
                    competition_score=None,
                    growth_score=None,
                    monetization_score=None,
                    outlier_rate=None,
                    avg_vph=None,
                    score_calculated_at=None
                ))

        # Obter subnichos com scores
        subniche_scores = self.subniche_score_repo.get_top_subniches(limit=30)
        subniches_with_score = []

        for score in subniche_scores:
            subniche = self.subniche_repo.get_by_id(score.subniche_id)
            if subniche:
                subniche_with_score = SubnicheWithScore(
                    id=subniche.id,
                    name=subniche.name,
                    description=subniche.description,
                    niche_id=subniche.niche_id,
                    created_at=subniche.created_at,
                    score=score.score,
                    competition_score=score.competition_score,
                    growth_score=score.growth_score,
                    monetization_score=score.monetization_score,
                    outlier_rate=score.outlier_rate,
                    avg_vph=score.avg_vph,
                    score_calculated_at=score.calculated_at
                )
                subniches_with_score.append(subniche_with_score)

        # Fallback: se não há subnichos com score, pega subnichos dos nichos retornados
        if not subniches_with_score and niches_with_score:
            seen = set()
            for nws in niches_with_score:
                for sub in self.subniche_repo.get_by_niche_id(nws.id):
                    if sub.id not in seen:
                        seen.add(sub.id)
                        subniches_with_score.append(SubnicheWithScore(
                            id=sub.id,
                            name=sub.name,
                            description=sub.description,
                            niche_id=sub.niche_id,
                            created_at=sub.created_at,
                            score=None,
                            competition_score=None,
                            growth_score=None,
                            monetization_score=None,
                            outlier_rate=None,
                            avg_vph=None,
                            score_calculated_at=None
                        ))
                    if len(subniches_with_score) >= 15:
                        break
                if len(subniches_with_score) >= 15:
                    break

        # Aplicar filtros adicionais baseado no goal e tempo disponível
        if goal == "income":
            # Priorizar nichos com maior monetization_score
            niches_with_score.sort(key=lambda x: x.monetization_score or 0, reverse=True)
            subniches_with_score.sort(key=lambda x: x.monetization_score or 0, reverse=True)
        elif goal == "personal":
            # Priorizar nichos com menor competição
            niches_with_score.sort(key=lambda x: x.competition_score or 100)
            subniches_with_score.sort(key=lambda x: x.competition_score or 100)
        elif goal == "business":
            # Balance entre crescimento e monetização
            niches_with_score.sort(
                key=lambda x: ((x.growth_score or 0) + (x.monetization_score or 0)) / 2, 
                reverse=True
            )
            subniches_with_score.sort(
                key=lambda x: ((x.growth_score or 0) + (x.monetization_score or 0)) / 2, 
                reverse=True
            )
        
        # Salvar no cache antes de retornar
        recommendations_data = {
            "niches": niches_with_score[:10],
            "subniches": subniches_with_score[:15]
        }
        self.cache.set_recommendations(goal, country, time_available_hours, recommendations_data)
        
        return niches_with_score[:10], subniches_with_score[:15]

    def get_niche_subniches(self, niche_id: int) -> List[SubnicheWithScore]:
        """Retorna subnichos de um nicho específico com seus scores."""
        subniche_scores = self.subniche_score_repo.get_latest_by_niche_id(niche_id)
        subniches_with_score = []
        
        for score in subniche_scores:
            subniche = self.subniche_repo.get_by_id(score.subniche_id)
            if subniche:
                subniche_with_score = SubnicheWithScore(
                    id=subniche.id,
                    name=subniche.name,
                    description=subniche.description,
                    niche_id=subniche.niche_id,
                    created_at=subniche.created_at,
                    score=score.score,
                    competition_score=score.competition_score,
                    growth_score=score.growth_score,
                    monetization_score=score.monetization_score,
                    outlier_rate=score.outlier_rate,
                    avg_vph=score.avg_vph,
                    score_calculated_at=score.calculated_at
                )
                subniches_with_score.append(subniche_with_score)
        
        return sorted(subniches_with_score, key=lambda x: x.score or 0, reverse=True)

    def get_subniche_formats(self, subniche_id: int) -> List:
        """Retorna formatos de vídeo recomendados para um subnicho."""
        from app.schemas.starter import VideoFormat
        
        formats = self.video_format_repo.get_by_subniche_id(subniche_id)
        return [VideoFormat.model_validate(f) for f in formats]

    def generate_content_plan(self, request: ContentPlanGenerationRequest, user_id: UUID) -> ContentPlanGenerationResponse:
        """
        Gera um plano de conteúdo personalizado baseado no nicho/subnicho e perfil do usuário.
        """
        # Obter informações do nicho/subnicho
        # Mudar para buscar por source (string) em vez de ID
        niche = self.niche_repo.get_by_name(request.niche_id)
        if not niche:
            raise ValueError(f"Niche not found: {request.niche_id}")
        
        subniche = None
        if request.subniche_id:
            subniche = self.subniche_repo.get_by_id(request.subniche_id)
        
        # Obter scores para dificuldade e probabilidade de sucesso
        niche_score = self.niche_score_repo.get_latest_by_niche_id(niche.id)
        subniche_score = None
        if request.subniche_id:
            subniche_score = self.subniche_score_repo.get_latest_by_subniche_id(request.subniche_id)
        
        # Calcular métricas do plano
        estimated_videos = self._calculate_estimated_videos(request.period_days, request.time_available_hours)
        difficulty_level = self._calculate_difficulty_level(niche_score, subniche_score)
        success_probability = self._calculate_success_probability(niche_score, subniche_score, request.goal)
        
        # Gerar os 7 (ou period_days) dias com tarefas prontas: topic, title, hook, script (array), CTA, etc.
        format_type = request.format or "shorts"
        effort_type = request.effort or "30min"
        mode_type = request.mode or "viral"
        days = self._generate_plan_days(
            niche=niche,
            subniche=subniche,
            period_days=request.period_days,
            format_type=format_type,
            effort_type=effort_type,
            mode_type=mode_type,
        )
        milestones = self._generate_milestones(request.period_days)
        plan_data = {
            "niche": niche.name,
            "subniche": subniche.name if subniche else None,
            "period_days": request.period_days,
            "format": format_type,
            "effort": effort_type,
            "mode": mode_type,
            "days": days,
            "estimated_videos": estimated_videos,
            "difficulty_level": difficulty_level,
            "milestones": milestones,
        }
        plan_json = json.dumps(plan_data, ensure_ascii=False)
        
        # Criar o plano no banco
        content_plan = ContentPlan(
            user_id=str(user_id),
            niche_id=niche.id,
            subniche_id=subniche.id if subniche else None,
            period_days=request.period_days,
            plan_json=plan_json
        )
        
        created_plan = self.content_plan_repo.create(content_plan)
        
        # Criar progress tracking inicial
        try:
            self._create_initial_progress(created_plan, user_id)
        except Exception as e:
            logger.error(f"Error creating initial progress: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # Converter para schema Pydantic para a resposta
        try:
            plan_pydantic = ContentPlanSchema(
                id=str(created_plan.id),
                user_id=str(created_plan.user_id),
                niche_id=created_plan.niche_id,
                subniche_id=created_plan.subniche_id,
                period_days=created_plan.period_days,
                plan_json=created_plan.plan_json,
                created_at=created_plan.created_at
            )
        except Exception as e:
            logger.error(f"Error creating ContentPlanSchema: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        return ContentPlanGenerationResponse(
            plan=plan_pydantic,
            estimated_videos=estimated_videos,
            difficulty_level=difficulty_level,
            success_probability=success_probability
        )

    def _calculate_estimated_videos(self, period_days: int, time_available_hours: Optional[int]) -> int:
        """Calcula número estimado de vídeos baseado no tempo disponível."""
        if not time_available_hours:
            # Padrão: 1 vídeo a cada 3 dias
            return max(1, period_days // 3)
        
        # Estimativa: 4 horas por vídeo (roteiro, gravação, edição)
        videos_per_day = time_available_hours / 24 / 4
        return max(1, int(period_days * videos_per_day))

    def _calculate_difficulty_level(self, niche_score, subniche_score) -> str:
        """Calcula nível de dificuldade baseado nos scores."""
        score = 50.0
        if subniche_score is not None:
            score = subniche_score.score
        elif niche_score is not None:
            score = niche_score.score
        
        if score >= 80:
            return "easy"
        elif score >= 60:
            return "medium"
        elif score >= 40:
            return "hard"
        else:
            return "expert"

    def _calculate_success_probability(self, niche_score, subniche_score, goal: Optional[str]) -> float:
        """Calcula probabilidade de sucesso baseado nos scores e objetivo."""
        base_score = 50.0
        monetization = 50.0
        competition = 50.0
        if subniche_score is not None:
            base_score = subniche_score.score
            monetization = subniche_score.monetization_score
            competition = subniche_score.competition_score
        elif niche_score is not None:
            base_score = niche_score.score
            monetization = niche_score.monetization_score
            competition = niche_score.competition_score

        if goal == "income":
            monetization_factor = monetization / 100
            return min(95, base_score * 0.7 + monetization_factor * 30)
        elif goal == "personal":
            competition_factor = 1 - (competition / 100)
            return min(95, base_score * 0.6 + competition_factor * 40)
        else:
            return min(95, base_score * 0.8 + 10)

    def _generate_plan_structure(self, niche, subniche, period_days: int, 
                               time_available_hours: Optional[int], goal: Optional[str]) -> Dict:
        """Gera estrutura JSON do plano de conteúdo."""
        # Obter formatos recomendados
        formats = []
        if subniche:
            formats = self.video_format_repo.get_by_subniche_id(subniche.id)
        if not formats:
            formats = self.video_format_repo.get_by_niche_id(niche.id)
        
        # Estrutura básica do plano
        plan = {
            "niche": niche.name,
            "subniche": subniche.name if subniche else None,
            "period_days": period_days,
            "time_available_hours": time_available_hours,
            "goal": goal,
            "recommended_formats": [
                {
                    "name": f.name,
                    "hook_template": f.hook_template,
                    "structure": json.loads(f.structure_json) if f.structure_json else None,
                    "duration_seconds": f.recommended_duration_seconds,
                    "cta_template": f.cta_template
                }
                for f in formats[:3]  # Top 3 formatos
            ],
            "content_calendar": self._generate_content_calendar(period_days, formats),
            "milestones": self._generate_milestones(period_days),
            "tips": self._generate_tips(niche, subniche, goal)
        }
        
        return json.dumps(plan, ensure_ascii=False)

    def _generate_content_calendar(self, period_days: int, formats: List) -> List[Dict]:
        """Gera calendário de conteúdo para o período."""
        calendar = []
        videos_per_week = max(1, len(formats))
        
        for week in range(period_days // 7 + 1):
            for day in range(min(7, period_days - week * 7)):
                day_number = week * 7 + day + 1
                if day_number % (7 // videos_per_week) == 0:  # Dias de upload
                    format_idx = (day_number // (7 // videos_per_week)) % len(formats) if formats else 0
                    calendar.append({
                        "day": day_number,
                        "week": week + 1,
                        "action": "upload_video",
                        "format_suggestion": formats[format_idx].name if formats else "Default",
                        "status": "pending"
                    })
                else:
                    calendar.append({
                        "day": day_number,
                        "week": week + 1,
                        "action": "prepare_content",
                        "status": "pending"
                    })
        
        return calendar

    def _generate_plan_days(
        self,
        niche,
        subniche,
        period_days: int,
        format_type: str = "shorts",
        effort_type: str = "30min",
        mode_type: str = "viral",
    ) -> List[Dict]:
        """
        Gera os dias do plano com tarefas prontas por dia: topic, title, hook, script (array), CTA, etc.
        mode: safe (fácil) | viral (crescer rápido) | authority (sólido).
        """
        niche_name = niche.name if niche else "Seu nicho"
        subniche_name = subniche.name if subniche else niche_name
        days_list = []
        topic_templates = [
            f"Por que {subniche_name} importa?",
            f"O maior erro em {subniche_name} (e como evitar)",
            f"3 dicas rápidas sobre {niche_name}",
            f"O que ninguém te conta sobre {subniche_name}",
            f"Como começar em {subniche_name} hoje",
            f"Resultados reais em {niche_name}",
            f"Próximos passos em {subniche_name}",
        ]
        duration = "45-60s" if format_type == "shorts" else "8-12 min" if format_type == "long" else "45s ou 8 min"
        publishing_default = "18:00" if effort_type == "15min" else "19:00" if effort_type == "30min" else "20:00"
        estimated_sec = 45 if format_type == "shorts" else 600

        for day_num in range(1, min(period_days + 1, 31)):
            topic = topic_templates[(day_num - 1) % len(topic_templates)]
            title = f"Isso aqui vai mudar como você vê {subniche_name} (Dia {day_num})"
            hook = f"Você tá cometendo esse erro em {niche_name} e nem percebe. Nesse vídeo você descobre."
            # script como array de blocos (spec)
            script_blocks = [
                hook,
                f"Hoje a gente fala de {topic.lower()}.",
                f"O que a maioria não sabe sobre {subniche_name}: vale a pena focar no básico antes de avançar.",
                "Se inscreve, ativa o sininho e comenta qual sua maior dúvida sobre o assunto.",
            ]
            cta = "Se inscreve e ativa o sininho para não perder os próximos vídeos."
            hashtags = [f"#{niche_name.replace(' ', '')}", f"#{subniche_name.replace(' ', '')}", "#shorts", "#dica"]
            if format_type == "long":
                hashtags = [h for h in hashtags if h != "#shorts"] + ["#youtube"]
            retention_tip = "Comece forte nos primeiros 3 segundos. Mantenha o ritmo e recapitule o gancho no final."
            difficulty = "easy" if mode_type == "safe" else "medium" if mode_type == "authority" else "easy"
            days_list.append({
                "day": day_num,
                "topic": topic,
                "title": title,
                "hook": hook,
                "script": script_blocks,
                "cta": cta,
                "hashtags": hashtags,
                "duration": duration,
                "publishing_time": publishing_default,
                "estimatedDurationSec": estimated_sec,
                "bestPostingTime": publishing_default,
                "difficulty": difficulty,
                "retention_tip": retention_tip,
                "thumbnail_prompt": f"Thumbnail sobre {topic}: rosto expressivo, texto de impacto.",
                "retention_tips": [retention_tip],
            })
        return days_list

    def _generate_milestones(self, period_days: int) -> List[Dict]:
        """Gera marcos de progresso para o plano."""
        milestones = []
        
        # Marcos baseados no período
        if period_days >= 30:
            milestones.extend([
                {"day": 7, "title": "Primeiro Vídeo Publicado", "description": "Publique seu primeiro vídeo no nicho"},
                {"day": 14, "title": "Análise Inicial", "description": "Analise as métricas do primeiro vídeo"},
                {"day": 30, "title": "Consolidação", "description": "Consolide sua estratégia baseado nos resultados"}
            ])
        elif period_days >= 14:
            milestones.extend([
                {"day": 3, "title": "Primeiro Vídeo", "description": "Publique seu primeiro vídeo"},
                {"day": 7, "title": "Ajustes", "description": "Faça ajustes baseado no feedback"},
                {"day": 14, "title": "Resultados", "description": "Analise os resultados do período"}
            ])
        else:
            milestones.extend([
                {"day": 1, "title": "Planejamento", "description": "Planeje seu primeiro vídeo"},
                {"day": period_days // 2, "title": "Execução", "description": "Publique seu vídeo"},
                {"day": period_days, "title": "Análise", "description": "Analise os resultados"}
            ])
        
        return milestones

    def _generate_tips(self, niche, subniche, goal: Optional[str]) -> List[str]:
        """Gera dicas personalizadas baseadas no nicho e objetivo."""
        tips = [
            f"Foque em conteúdo sobre {niche.name.lower()} para estabelecer autoridade",
            "Mantenha uma frequência consistente de uploads",
            "Interaja com seu público nos comentários"
        ]
        
        if subniche:
            tips.insert(0, f"Explore o subnicho {subniche.name.lower()} que tem menos competição")
        
        if goal == "income":
            tips.extend([
                "Otimize seus títulos e thumbnails para CTR",
                "Pesquise palavras-chave para SEO do YouTube",
                "Considere monetização múltipla (ads, patrocínios, etc)"
            ])
        elif goal == "personal":
            tips.extend([
                "Seja autêntico e mostre sua personalidade",
                "Conecte-se genuinamente com seu público",
                "Foque em qualidade sobre quantidade"
            ])
        
        return tips

    def _create_initial_progress(self, content_plan: ContentPlan, user_id: UUID):
        """Cria entradas iniciais de progresso apenas para os dias (Dia 1..N). Marcos não entram na checklist principal."""
        plan_data = json.loads(content_plan.plan_json) if content_plan.plan_json else {}
        days = plan_data.get("days", [])

        for day_entry in days[:30]:
            day_num = day_entry.get("day", len(days) + 1)
            progress = UserProgress(
                user_id=user_id,
                plan_id=content_plan.id,
                step=f"day_{day_num}",
                status="pending"
            )
            self.progress_repo.create_or_update(progress)

    def update_progress(self, user_id: UUID, plan_id: str, step: str, status: str) -> float:
        """Atualiza progresso do usuário e retorna taxa de conclusão."""
        from app.models.niche import UserProgress as UserProgressORM
        plan_uuid = UUID(plan_id) if isinstance(plan_id, str) else plan_id
        progress = UserProgressORM(
            user_id=user_id,
            plan_id=plan_uuid,
            step=step,
            status=status,
        )
        self.progress_repo.create_or_update(progress)
        completion_rate = self.progress_repo.get_completion_rate(str(user_id), plan_id)
        return completion_rate

    def get_content_plan_status(self, user_id: UUID) -> Dict:
        """
        Status para fluxo Caso A/B/C: has_session (tem nicho), has_plan, selected_niche, etc.
        Como não temos starter_sessions, derivamos do último plano do usuário.
        """
        plans = self.content_plan_repo.get_by_user_id(str(user_id))
        has_plan = len(plans) > 0
        if not plans:
            return {
                "has_session": False,
                "has_plan": False,
                "session_id": None,
                "selected_niche": None,
                "selected_subniche": None,
                "last_plan_id": None,
            }
        last = plans[0]
        plan_data = json.loads(last.plan_json) if last.plan_json else {}
        return {
            "has_session": True,
            "has_plan": True,
            "session_id": str(last.id),
            "selected_niche": plan_data.get("niche"),
            "selected_subniche": plan_data.get("subniche"),
            "last_plan_id": str(last.id),
        }

    def get_user_plans(self, user_id: UUID) -> List[ContentPlanSchema]:
        """Retorna todos os planos de conteúdo do usuário."""
        plans = self.content_plan_repo.get_by_user_id(str(user_id))
        result = []
        for p in plans:
            result.append(ContentPlanSchema(
                id=str(p.id),
                user_id=str(p.user_id),
                niche_id=int(p.niche_id),
                subniche_id=int(p.subniche_id) if p.subniche_id is not None else None,
                period_days=int(p.period_days),
                plan_json=p.plan_json,
                created_at=p.created_at,
            ))
        return result

    def generate_day_variation(self, user_id: UUID, plan_id: str, day_number: int) -> Optional[Dict]:
        """
        Gera uma nova versão (título, hook, script, CTA) para um dia do plano.
        Retorna o conteúdo novo; não persiste (front pode copiar ou aplicar depois).
        """
        plan = self.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            return None
        plan_data = json.loads(plan.plan_json) if plan.plan_json else {}
        days = plan_data.get("days", [])
        day_entry = next((d for d in days if d.get("day") == day_number), None)
        if not day_entry:
            return None
        niche_name = plan_data.get("niche", "Nicho")
        subniche_name = plan_data.get("subniche", niche_name)
        # Variação simples (template alternativo)
        title = f"Outra versão: {day_entry.get('topic', '')} — Dia {day_number}"
        hook = f"A maioria erra isso em {niche_name}. No vídeo de hoje você acerta."
        script = [
            hook,
            day_entry.get("topic", ""),
            f"Dica prática para {subniche_name}: foque em um ponto por vídeo.",
            "Se inscreve e ativa o sininho para não perder os próximos.",
        ]
        cta = "Comenta aqui qual sua dúvida que a gente responde nos próximos vídeos."
        return {
            "dayNumber": day_number,
            "newTitle": title,
            "newHook": hook,
            "newScript": script,
            "newCta": cta,
        }

    def get_plan_progress(self, user_id: UUID, plan_id: str) -> Tuple[List[UserProgress], float]:
        """Retorna progresso detalhado de um plano."""
        from app.schemas.starter import UserProgress as UserProgressSchema
        progress_list = self.progress_repo.get_by_user_and_plan(str(user_id), plan_id)
        completion_rate = self.progress_repo.get_completion_rate(str(user_id), plan_id)
        result = []
        for p in progress_list:
            result.append(UserProgressSchema(
                id=p.id,
                user_id=str(p.user_id),
                plan_id=str(p.plan_id),
                step=p.step,
                status=p.status,
                updated_at=p.updated_at,
            ))
        return result, completion_rate

    def classify_video(self, video_id: str) -> Tuple[Optional[int], Optional[int]]:
        """
        Classifica um vídeo em niche e subnicho.
        
        Returns:
            Tuple[niche_id, subniche_id]
        """
        try:
            from app.models.video import Video
            video = self.db.get(Video, video_id)
            if not video:
                return None, None
            
            return self.niche_classifier.classify_video(video)
            
        except Exception as e:
            logger.error(f"Error classifying video {video_id}: {e}")
            return None, None

    def batch_classify_videos(self, video_ids: List[str]) -> Dict[str, Tuple[Optional[int], Optional[int]]]:
        """
        Classifica múltiplos vídeos em batch.
        
        Returns:
            Dict[video_id, (niche_id, subniche_id)]
        """
        try:
            from app.models.video import Video
            videos = []
            
            for video_id in video_ids:
                video = self.db.get(Video, video_id)
                if video:
                    videos.append(video)
            
            return self.niche_classifier.batch_classify_videos(videos)
            
        except Exception as e:
            logger.error(f"Error batch classifying videos: {e}")
            return {}

    def get_classifier_stats(self) -> Dict[str, int]:
        """Retorna estatísticas do classificador."""
        return self.niche_classifier.get_classification_stats()

    def generate_video_script(self, user_id: str, niche: str, subniche: str, 
                           duration_minutes: int = 10, style: str = "educational",
                           provider: Optional[str] = None, model: Optional[str] = None) -> Dict[str, Any]:
        """
        Gera script para vídeo usando LLM do usuário.
        """
        try:
            prompt = f"""
            Generate a {duration_minutes}-minute YouTube video script about {subniche} in {niche} niche.
            Style: {style}
            
            Please include:
            1. Hook (first 30 seconds) - Grab attention immediately
            2. Introduction - Brief overview of what will be covered
            3. Main content - 3-5 key points with examples
            4. Conclusion - Summary and key takeaways
            5. Call to action - Subscribe, like, comment
            6. Suggested title ideas (3-5 options)
            
            Format the script clearly with:
            - Timestamps for each section
            - Speaker notes in [brackets]
            - Visual cues in (parentheses)
            - Estimated duration for each section
            
            Make it engaging and suitable for YouTube audience.
            """
            
            result = self.llm_service.generate_content(
                user_id=user_id,
                prompt=prompt,
                request_type="script_generation",
                provider=provider,
                model=model,
                max_tokens=2500,
                temperature=0.7
            )
            
            return {
                "script": result["content"],
                "metadata": {
                    "niche": niche,
                    "subniche": subniche,
                    "duration_minutes": duration_minutes,
                    "style": style,
                    "provider": result["provider"],
                    "model": result["model"],
                    "tokens_used": result["tokens_used"],
                    "cost_usd": result["cost_usd"],
                    "response_time_ms": result["response_time_ms"]
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating video script: {e}")
            raise

    def generate_video_titles(self, user_id: str, topic: str, niche: str, 
                           count: int = 5, provider: Optional[str] = None, 
                           model: Optional[str] = None) -> Dict[str, Any]:
        """
        Gera títulos para vídeo usando LLM do usuário.
        """
        try:
            prompt = f"""
            Generate {count} compelling YouTube video titles about "{topic}" in {niche} niche.
            
            Follow these YouTube best practices:
            1. Keep titles under 60 characters when possible for mobile display
            2. Use numbers and emotional triggers (How to, 5 Ways, etc.)
            3. Include relevant keywords for SEO
            4. Create curiosity without being clickbait
            5. Be specific and value-driven
            6. Consider using questions or controversial statements
            7. Include power words: Amazing, Ultimate, Complete, etc.
            
            Format as a numbered list with brief explanation for each title's strategy.
            """
            
            result = self.llm_service.generate_content(
                user_id=user_id,
                prompt=prompt,
                request_type="title_generation",
                provider=provider,
                model=model,
                max_tokens=600,
                temperature=0.8
            )
            
            return {
                "titles": result["content"],
                "metadata": {
                    "topic": topic,
                    "niche": niche,
                    "count_requested": count,
                    "provider": result["provider"],
                    "model": result["model"],
                    "tokens_used": result["tokens_used"],
                    "cost_usd": result["cost_usd"],
                    "response_time_ms": result["response_time_ms"]
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating video titles: {e}")
            raise

    def generate_content_ideas(self, user_id: str, niche: str, subniche: str,
                            count: int = 10, provider: Optional[str] = None,
                            model: Optional[str] = None) -> Dict[str, Any]:
        """
        Gera ideias de conteúdo usando LLM do usuário.
        """
        try:
            prompt = f"""
            Generate {count} YouTube video content ideas for {subniche} in the {niche} niche.
            
            For each idea, provide:
            1. Catchy title concept
            2. Brief description (2-3 sentences)
            3. Target audience
            4. Estimated difficulty level (Beginner/Intermediate/Advanced)
            5. Potential viral score (1-10)
            6. Suggested video format (Tutorial, Review, Commentary, etc.)
            
            Focus on:
            - Trending topics in the niche
            - Problems viewers want solved
            - Unique angles not covered by competitors
            - Seasonal or timely content
            - Evergreen content that stays relevant
            
            Format as a numbered list with clear sections.
            """
            
            result = self.llm_service.generate_content(
                user_id=user_id,
                prompt=prompt,
                request_type="content_ideas",
                provider=provider,
                model=model,
                max_tokens=2000,
                temperature=0.9
            )
            
            return {
                "ideas": result["content"],
                "metadata": {
                    "niche": niche,
                    "subniche": subniche,
                    "count_requested": count,
                    "provider": result["provider"],
                    "model": result["model"],
                    "tokens_used": result["tokens_used"],
                    "cost_usd": result["cost_usd"],
                    "response_time_ms": result["response_time_ms"]
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating content ideas: {e}")
            raise

    def get_user_llm_configs(self, user_id: str) -> List[Dict[str, Any]]:
        """Retorna configurações LLM do usuário."""
        return self.llm_service.get_user_llm_configs(user_id)

    def get_llm_usage_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Retorna estatísticas de uso das LLMs do usuário."""
        return self.llm_service.get_usage_stats(user_id, days)
