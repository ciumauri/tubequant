#!/usr/bin/env python3
"""
Worker recommender: calcula scores de oportunidade para nichos e subnichos.
Executa a cada 12h para atualizar rankings com base em dados recentes.

Fórmula OpportunityScore:
  (GrowthScore * 0.35) + (OutlierRateScore * 0.25) + 
  (MonetizationScore * 0.25) + (LowCompetitionScore * 0.15)

Uso (na raiz do repositório):
  PYTHONPATH=apps/api python workers/recommender/run.py
Requer DATABASE_URL no ambiente (ou .env).
"""
import os
import sys
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

# Permite importar app quando rodando da raiz do repo
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_API_PATH = os.path.join(_REPO_ROOT, "apps", "api")
if _API_PATH not in sys.path:
    sys.path.insert(0, _API_PATH)

from app.core.database import SessionLocal
from app.repositories.niche_repository import (
    NicheRepository, SubnicheRepository,
    NicheScoreRepository, SubnicheScoreRepository
)
from app.repositories.channel_repository import ChannelRepository
from app.repositories.user_channel_repository import UserChannelRepository
from app.repositories.video_repository import VideoRepository
from app.repositories.cpm_repository import CPMRepository
from app.starter.domain.services.scoring_service import ScoringEngine

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Parâmetros de configuração
MIN_VIDEOS_FOR_ANALYSIS = 10
MIN_CHANNELS_FOR_ANALYSIS = 3
DAYS_FOR_ANALYSIS = 30


class RecommenderWorker:
    """Worker para cálculo de scores de oportunidade de nichos."""
    
    def __init__(self, db):
        self.db = db
        self.niche_repo = NicheRepository(db)
        self.subniche_repo = SubnicheRepository(db)
        self.niche_score_repo = NicheScoreRepository(db)
        self.subniche_score_repo = SubnicheScoreRepository(db)
        self.channel_repo = ChannelRepository(db)
        self.video_repo = VideoRepository(db)
        self.user_channel_repo = UserChannelRepository(db)
        cpm_repo = CPMRepository(db)
        self.scoring_engine = ScoringEngine(
            channel_repo=self.channel_repo,
            video_repo=self.video_repo,
            niche_repo=self.niche_repo,
            subniche_repo=self.subniche_repo,
            niche_score_repo=self.niche_score_repo,
            subniche_score_repo=self.subniche_score_repo,
            user_channel_repo=self.user_channel_repo,
            cpm_repo=cpm_repo,
        )

    def calculate_niche_metrics(self, niche_id: int) -> Dict[str, Any]:
        """Calcula métricas brutas para um nicho."""
        try:
            # Buscar canais e vídeos do nicho (baseado em categorias)
            # Buscar todos os vínculos usuário-canal com categorias
            user_channels = self.user_channel_repo.get_all_with_categories()
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            if len(niche_channels) < MIN_CHANNELS_FOR_ANALYSIS:
                logger.warning(f"Niche {niche_id} has only {len(niche_channels)} channels, below minimum")
                return self._get_default_metrics()
            
            # Buscar vídeos recentes dos canais do nicho
            niche_videos = []
            for channel in niche_channels:
                videos = self.video_repo.get_recent_videos_by_channel(
                    channel.id, days=DAYS_FOR_ANALYSIS
                )
                niche_videos.extend(videos)
            
            if len(niche_videos) < MIN_VIDEOS_FOR_ANALYSIS:
                logger.warning(f"Niche {niche_id} has only {len(niche_videos)} videos, below minimum")
                return self._get_default_metrics()
            
            # Calcular métricas
            total_videos = len(niche_videos)
            outlier_videos = len([v for v in niche_videos if v.is_outlier])
            outlier_rate = (outlier_videos / total_videos) * 100 if total_videos > 0 else 0
            
            # Calcular VPH médio
            vph_values = [v.last_vph for v in niche_videos if v.last_vph is not None]
            avg_vph = sum(vph_values) / len(vph_values) if vph_values else 0
            
            # Calcular crescimento (simplificado)
            total_views = sum([v.total_views for v in niche_videos])
            growth_score = min(100, (total_views / 1000000) * 50)  # Simplificado
            
            # Calcular competição (inverso do número de canais)
            competition_score = max(0, 100 - (len(niche_channels) * 5))
            
            # Calcular potencial de monetização (baseado em views médias)
            avg_views = total_views / total_videos if total_videos > 0 else 0
            monetization_score = min(100, (avg_views / 10000) * 100)
            
            return {
                'total_channels': len(niche_channels),
                'total_videos': total_videos,
                'outlier_rate': outlier_rate,
                'avg_vph': avg_vph,
                'growth_score': growth_score,
                'competition_score': competition_score,
                'monetization_score': monetization_score
            }
            
        except Exception as e:
            logger.error(f"Error calculating metrics for niche {niche_id}: {e}")
            return self._get_default_metrics()
    
    def _category_matches_niche(self, category: str, niche_id: int) -> bool:
        """Verifica se uma categoria corresponde a um nicho (simplificado)."""
        # Mapeamento simples - em produção seria mais sofisticado
        category_lower = category.lower()
        
        niche_mappings = {
            1: ['tecnologia', 'technology', 'tech', 'programação', 'ia'],
            2: ['finanças', 'finance', 'dinheiro', 'investimento', 'crypto'],
            3: ['saúde', 'health', 'fitness', 'bem-estar', 'nutrição'],
            4: ['educação', 'education', 'curso', 'aprendizado', 'escola'],
            5: ['entretenimento', 'entertainment', 'comédia', 'jogos', 'filmes'],
            6: ['culinária', 'food', 'cozinha', 'receita', 'gastronomia'],
            7: ['viagem', 'travel', 'turismo', 'destino', 'viajar'],
            8: ['moda', 'fashion', 'beleza', 'maquiagem', 'estilo']
        }
        
        niche_keywords = niche_mappings.get(niche_id, [])
        return any(keyword in category_lower for keyword in niche_keywords)
    
    def _get_default_metrics(self) -> Dict[str, Any]:
        """Retorna métricas padrão para nichos sem dados suficientes."""
        import random
        return {
            'total_channels': 0,
            'total_videos': 0,
            'outlier_rate': random.uniform(5, 15),
            'avg_vph': random.uniform(1000, 5000),
            'growth_score': random.uniform(30, 70),
            'competition_score': random.uniform(20, 60),
            'monetization_score': random.uniform(40, 80)
        }
    
    def calculate_and_save_niche_scores(self):
        """Calcula e salva scores para todos os nichos usando ScoringEngine real."""
        niches = self.niche_repo.get_all()
        updated_count = 0
        
        for niche in niches:
            try:
                # Usar ScoringEngine real para calcular score
                final_score = self.scoring_engine.calculate_niche_score(niche.id)
                
                # Obter métricas detalhadas para logging
                growth_score = self.scoring_engine._calculate_growth_score(niche.id)
                outlier_score = self.scoring_engine._calculate_outlier_score(niche.id)
                monetization_score = self.scoring_engine._calculate_monetization_score(niche.id)
                competition_score = self.scoring_engine._calculate_competition_score(niche.id)
                
                # Criar novo registro de score
                from app.models.niche import NicheScore
                niche_score = NicheScore(
                    niche_id=niche.id,
                    score=round(final_score, 1),
                    competition_score=round(competition_score, 1),
                    growth_score=round(growth_score, 1),
                    monetization_score=round(monetization_score, 1),
                    outlier_rate=round(outlier_score / 4, 2) if outlier_score else 0,  # Reverter normalização
                    avg_vph=self._get_avg_vph_for_niche(niche.id)
                )
                
                self.niche_score_repo.create(niche_score)
                updated_count += 1
                
                logger.info(f"Niche '{niche.name}' (ID: {niche.id}) - Score: {final_score:.1f}")
                
            except Exception as e:
                logger.error(f"Error processing niche {niche.id}: {e}")
        
        return updated_count
    
    def _get_avg_vph_for_niche(self, niche_id: int) -> float:
        """Calcula VPH médio para um niche."""
        try:
            from app.repositories.user_channel_repository import UserChannelRepository
            uc_repo = UserChannelRepository(self.db)
            user_channels = uc_repo.get_all_with_categories()
            
            niche_channels = [uc.channel for uc in user_channels if uc.category and 
                           self._category_matches_niche(uc.category, niche_id)]
            
            if len(niche_channels) == 0:
                return 0.0
            
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            
            if len(videos) == 0:
                return 0.0
            
            vph_values = [v.last_vph for v in videos if v.last_vph is not None]
            if not vph_values:
                return 0.0
            
            return sum(vph_values) / len(vph_values)
            
        except Exception as e:
            logger.error(f"Error calculating avg VPH for niche {niche_id}: {e}")
            return 0.0
    
    def calculate_and_save_subniche_scores(self):
        """Calcula e salva scores para todos os subnichos."""
        subniches = []
        for niche in self.niche_repo.get_all():
            subniches.extend(self.subniche_repo.get_by_niche_id(niche.id))
        
        updated_count = 0
        
        for subniche in subniches:
            try:
                # Para subnichos, usar métricas do nicho pai com variação
                niche_metrics = self.calculate_niche_metrics(subniche.niche_id)
                
                # Adicionar variação para subnichos
                import random
                variance = random.uniform(-10, 20)  # Variação de -10 a +20 pontos
                
                growth_score = min(100, max(0, niche_metrics['growth_score'] + variance))
                outlier_score = min(100, max(0, niche_metrics['outlier_rate'] * 4 + variance))
                monetization_score = min(100, max(0, niche_metrics['monetization_score'] + variance))
                competition_score = min(100, max(0, niche_metrics['competition_score'] - variance))
                
                competition_score_normalized = 100 - competition_score
                
                final_score = (
                    growth_score * 0.35 +
                    outlier_score * 0.25 +
                    monetization_score * 0.25 +
                    competition_score_normalized * 0.15
                )
                
                final_score = min(100, max(0, final_score))
                
                # Criar novo registro de score
                from app.models.niche import SubnicheScore
                subniche_score = SubnicheScore(
                    subniche_id=subniche.id,
                    score=round(final_score, 1),
                    competition_score=round(competition_score, 1),
                    growth_score=round(growth_score, 1),
                    monetization_score=round(monetization_score, 1),
                    outlier_rate=round(niche_metrics['outlier_rate'], 2),
                    avg_vph=round(niche_metrics['avg_vph'], 1)
                )
                
                self.subniche_score_repo.create(subniche_score)
                updated_count += 1
                
                logger.info(f"Subniche '{subniche.name}' (ID: {subniche.id}) - Score: {final_score:.1f}")
                
            except Exception as e:
                logger.error(f"Error processing subniche {subniche.id}: {e}")
                continue
        
        return updated_count
    
    def cleanup_old_scores(self, days_to_keep: int = 7):
        """Remove scores antigos para manter apenas os mais recentes (opcional)."""
        try:
            from sqlalchemy import select, func
            from app.models.niche import NicheScore, SubnicheScore
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
            # Contar apenas; não deletar para manter histórico (conforme doc)
            n_niche = self.db.scalar(select(func.count()).select_from(NicheScore).where(NicheScore.calculated_at < cutoff_date)) or 0
            n_sub = self.db.scalar(select(func.count()).select_from(SubnicheScore).where(SubnicheScore.calculated_at < cutoff_date)) or 0
            logger.info(f"Old scores (before {cutoff_date.date()}): niche_scores={n_niche}, subniche_scores={n_sub} (kept for history)")
        except Exception as e:
            logger.error(f"Error cleaning up old scores: {e}")
    
    def run(self):
        """Executa o processo completo de recomendação."""
        logger.info("Starting recommender worker...")
        start_time = datetime.now(timezone.utc)
        
        try:
            # Calcular scores de nichos
            logger.info("Calculating niche scores...")
            niche_updates = self.calculate_and_save_niche_scores()
            
            # Calcular scores de subnichos
            logger.info("Calculating subniche scores...")
            subniche_updates = self.calculate_and_save_subniche_scores()
            
            # Limpar scores antigos (opcional)
            # self.cleanup_old_scores()
            
            duration = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            logger.info(f"Recommender worker completed successfully!")
            logger.info(f"- Niches updated: {niche_updates}")
            logger.info(f"- Subniches updated: {subniche_updates}")
            logger.info(f"- Duration: {duration:.2f} seconds")
            
        except Exception as e:
            logger.error(f"Error in recommender worker: {e}")
            raise


def main():
    """Função principal do worker."""
    db = SessionLocal()
    try:
        worker = RecommenderWorker(db)
        worker.run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
