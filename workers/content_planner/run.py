#!/usr/bin/env python3
"""
Worker content_planner: gera e atualiza planos de conteúdo para usuários.
Executa sob demanda ou 1x/dia para otimizar planos existentes.

Uso (na raiz do repositório):
  PYTHONPATH=apps/api python workers/content_planner/run.py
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
    NicheScoreRepository, SubnicheScoreRepository,
    VideoFormatRepository, ContentPlanRepository
)
from app.repositories.user_repository import UserRepository
from app.services.starter_service import StarterService

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ContentPlannerWorker:
    """Worker para geração e otimização de planos de conteúdo."""
    
    def __init__(self, db):
        self.db = db
        self.niche_repo = NicheRepository(db)
        self.subniche_repo = SubnicheRepository(db)
        self.niche_score_repo = NicheScoreRepository(db)
        self.subniche_score_repo = SubnicheScoreRepository(db)
        self.video_format_repo = VideoFormatRepository(db)
        self.content_plan_repo = ContentPlanRepository(db)
        self.user_repo = UserRepository(db)
        self.starter_service = StarterService(db)

    def optimize_existing_plans(self):
        """Otimiza planos existentes baseado em novos dados de scores."""
        try:
            # Buscar planos ativos (últimos 7 dias)
            recent_plans = []
            all_plans = []
            
            # Obter todos os usuários e seus planos
            users = self.user_repo.get_all_users()  # Método precisaria ser criado
            
            for user in users:
                user_plans = self.content_plan_repo.get_by_user_id(str(user.id))
                for plan in user_plans:
                    # Verificar se o plano é recente (menos de 7 dias)
                    if (datetime.now(timezone.utc) - plan.created_at).days <= 7:
                        recent_plans.append(plan)
                    all_plans.append(plan)
            
            logger.info(f"Found {len(recent_plans)} recent plans to optimize")
            
            optimized_count = 0
            for plan in recent_plans:
                try:
                    # Obter scores atualizados do nicho/subnicho
                    niche_score = self.niche_score_repo.get_latest_by_niche_id(plan.niche_id)
                    subniche_score = None
                    if plan.subniche_id:
                        subniche_score = self.subniche_score_repo.get_latest_by_subniche_id(plan.subniche_id)
                    
                    # Verificar se houve mudança significativa nos scores
                    old_plan_data = plan.plan_json
                    if old_plan_data:
                        import json
                        old_data = json.loads(old_plan_data) if isinstance(old_plan_data, str) else old_plan_data
                        
                        # Comparar scores e decidir se otimiza
                        should_optimize = self._should_optimize_plan(
                            old_data, niche_score, subniche_score
                        )
                        
                        if should_optimize:
                            # Gerar plano otimizado
                            optimized_plan = self._generate_optimized_plan(
                                plan, niche_score, subniche_score
                            )
                            
                            # Atualizar plano
                            plan.plan_json = optimized_plan
                            self.content_plan_repo.update(plan)
                            optimized_count += 1
                            
                            logger.info(f"Optimized plan {plan.id} for user {plan.user_id}")
                
                except Exception as e:
                    logger.error(f"Error optimizing plan {plan.id}: {e}")
                    continue
            
            logger.info(f"Optimized {optimized_count} content plans")
            return optimized_count
            
        except Exception as e:
            logger.error(f"Error in optimize_existing_plans: {e}")
            return 0

    def _should_optimize_plan(self, old_data: Dict, niche_score, subniche_score) -> bool:
        """Decide se um plano deve ser otimizado baseado na mudança de scores."""
        try:
            # Se scores melhoraram significativamente (+10 pontos)
            if niche_score and 'niche_score' in old_data:
                score_diff = niche_score.score - old_data['niche_score']
                if abs(score_diff) > 10:
                    return True
            
            # Se subnicho score mudou muito
            if subniche_score and 'subniche_score' in old_data:
                score_diff = subniche_score.score - old_data['subniche_score']
                if abs(score_diff) > 15:
                    return True
            
            return False
            
        except Exception:
            return False  # Em caso de erro, não otimiza

    def _generate_optimized_plan(self, plan, niche_score, subniche_score) -> str:
        """Gera uma versão otimizada do plano."""
        try:
            import json
            
            # Obter dados atuais do plano
            current_data = json.loads(plan.plan_json) if isinstance(plan.plan_json, str) else plan.plan_json
            
            # Atualizar scores no plano
            if niche_score:
                current_data['current_niche_score'] = niche_score.score
                current_data['niche_score_trend'] = 'improving' if niche_score.score > 50 else 'stable'
            
            if subniche_score:
                current_data['current_subniche_score'] = subniche_score.score
                current_data['subniche_score_trend'] = 'improving' if subniche_score.score > 50 else 'stable'
            
            # Adicionar recomendações baseadas nos novos scores
            recommendations = []
            
            if niche_score and niche_score.score > 70:
                recommendations.append("Seu nicho está com alto potencial de crescimento! Consid aumentar frequência.")
            
            if subniche_score and subniche_score.competition_score < 30:
                recommendations.append("Ótima escolha de subnicho! Baixa competição = mais oportunidades.")
            
            if niche_score and niche_score.outlier_rate > 20:
                recommendations.append("Alta taxa de outliers! Foque em formatos virais.")
            
            current_data['optimization_recommendations'] = recommendations
            current_data['last_optimized'] = datetime.now(timezone.utc).isoformat()
            
            return json.dumps(current_data, ensure_ascii=False)
            
        except Exception as e:
            logger.error(f"Error generating optimized plan: {e}")
            return plan.plan_json  # Retorna original em caso de erro

    def generate_suggestions_for_inactive_users(self):
        """Gera sugestões para usuários inativos."""
        try:
            # Buscar usuários sem planos recentes (últimos 30 dias)
            inactive_threshold = datetime.now(timezone.utc) - timedelta(days=30)
            
            # Esta lógica precisaria ser implementada baseada nos usuários existentes
            # Por enquanto, apenas log
            logger.info("Checking for inactive users without recent plans...")
            
            # Simulação - em produção buscaria usuários reais
            suggestions_generated = 0
            
            logger.info(f"Generated {suggestions_generated} suggestions for inactive users")
            return suggestions_generated
            
        except Exception as e:
            logger.error(f"Error generating suggestions: {e}")
            return 0

    def analyze_plan_performance(self):
        """Analisa performance dos planos criados."""
        try:
            # Buscar todos os planos
            all_plans = []
            
            # Análise simplificada
            total_plans = len(all_plans)
            completed_plans = 0  # Precisaria de lógica de completion
            
            if total_plans > 0:
                completion_rate = (completed_plans / total_plans) * 100
                logger.info(f"Plan Performance Analysis:")
                logger.info(f"- Total plans: {total_plans}")
                logger.info(f"- Completed plans: {completed_plans}")
                logger.info(f"- Completion rate: {completion_rate:.1f}%")
            
            return {
                'total_plans': total_plans,
                'completed_plans': completed_plans,
                'completion_rate': completion_rate if total_plans > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"Error analyzing plan performance: {e}")
            return {}

    def run(self, optimize_existing: bool = True, generate_suggestions: bool = True):
        """Executa o processo completo do content planner."""
        logger.info("Starting content planner worker...")
        start_time = datetime.now(timezone.utc)
        
        try:
            results = {}
            
            # Otimizar planos existentes
            if optimize_existing:
                logger.info("Optimizing existing content plans...")
                optimized_count = self.optimize_existing_plans()
                results['optimized_plans'] = optimized_count
            
            # Gerar sugestões para usuários inativos
            if generate_suggestions:
                logger.info("Generating suggestions for inactive users...")
                suggestions_count = self.generate_suggestions_for_inactive_users()
                results['suggestions_generated'] = suggestions_count
            
            # Analisar performance dos planos
            logger.info("Analyzing plan performance...")
            performance = self.analyze_plan_performance()
            results['performance_analysis'] = performance
            
            duration = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            logger.info(f"Content planner worker completed successfully!")
            for key, value in results.items():
                logger.info(f"- {key}: {value}")
            logger.info(f"- Duration: {duration:.2f} seconds")
            
            return results
            
        except Exception as e:
            logger.error(f"Error in content planner worker: {e}")
            raise


def main():
    """Função principal do worker."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Content Planner Worker')
    parser.add_argument('--optimize-only', action='store_true', 
                       help='Only optimize existing plans')
    parser.add_argument('--suggest-only', action='store_true', 
                       help='Only generate suggestions for inactive users')
    parser.add_argument('--analyze-only', action='store_true', 
                       help='Only analyze plan performance')
    
    args = parser.parse_args()
    
    db = SessionLocal()
    try:
        worker = ContentPlannerWorker(db)
        
        # Determinar o que executar baseado nos argumentos
        optimize_existing = not args.suggest_only and not args.analyze_only
        generate_suggestions = not args.optimize_only and not args.analyze_only
        
        worker.run(
            optimize_existing=optimize_existing,
            generate_suggestions=generate_suggestions
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
