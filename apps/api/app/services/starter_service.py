"""Serviço principal do Starter AI - recomendações e scoring."""
import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.starter.infrastructure.repositories import (
    NicheRepository, SubnicheRepository, NicheScoreRepository,
    SubnicheScoreRepository, VideoFormatRepository,
    ContentPlanRepository, UserProgressRepository,
    UserLaunchRepository, UserLaunchProgressRepository, UserLaunchStateRepository,
    UserVideoIdeaRepository,
    ChannelRepository, VideoRepository, UserChannelRepository, CPMRepository,
)
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress, UserVideoIdea
from app.models.user import User
from app.schemas.starter import (
    NicheWithScore, SubnicheWithScore, VideoFormat,
    RecommendationRequest, RecommendationResponse,
    ContentPlanGenerationRequest, ContentPlanGenerationResponse,
    ProgressUpdateRequest, ProgressUpdateResponse,
    NichesResponse, SubnichesResponse, VideoFormatsResponse, ContentPlansResponse,
    ContentPlan as ContentPlanSchema,
)
from app.core.config import settings
from app.starter.infrastructure.cache import create_starter_cache
from app.starter.domain.services.classifier_service import NicheClassifier
from app.services.hybrid_llm_service import HybridLLMService
from app.starter.domain.services.scoring_service import ScoringEngine
from app.starter.domain.services.planner_service import PlannerService
from app.starter.domain.services.recommender_service import sort_recommendations_by_goal

logger = logging.getLogger(__name__)


class StarterService:
    """Serviço principal do Starter AI."""
    
    def __init__(self, db: Session, redis_client=None, encryption_key: str = None):
        self.db = db
        # Repositórios (infra) — ScoringEngine do domínio Starter recebe apenas repos, sem Session
        channel_repo = ChannelRepository(db)
        video_repo = VideoRepository(db)
        niche_repo = NicheRepository(db)
        subniche_repo = SubnicheRepository(db)
        niche_score_repo = NicheScoreRepository(db)
        subniche_score_repo = SubnicheScoreRepository(db)
        user_channel_repo = UserChannelRepository(db)
        cpm_repo = CPMRepository(db)
        self.scoring_engine = ScoringEngine(
            channel_repo=channel_repo,
            video_repo=video_repo,
            niche_repo=niche_repo,
            subniche_repo=subniche_repo,
            niche_score_repo=niche_score_repo,
            subniche_score_repo=subniche_score_repo,
            user_channel_repo=user_channel_repo,
            cpm_repo=cpm_repo,
        )
        self.niche_classifier = NicheClassifier(niche_repo=niche_repo, subniche_repo=subniche_repo)
        self.niche_repo = niche_repo
        self.subniche_repo = subniche_repo
        self.niche_score_repo = niche_score_repo
        self.subniche_score_repo = subniche_score_repo
        self.video_format_repo = VideoFormatRepository(db)
        self.content_plan_repo = ContentPlanRepository(db)
        self.progress_repo = UserProgressRepository(db)
        self.launch_repo = UserLaunchRepository(db)
        self.launch_progress_repo = UserLaunchProgressRepository(db)
        self.launch_state_repo = UserLaunchStateRepository(db)
        self.video_idea_repo = UserVideoIdeaRepository(db)

        # Cache (infra Starter): Redis se enable_redis_cache e redis_url, senão o cliente passado ou memória
        _redis = redis_client
        if _redis is None and getattr(settings, "enable_redis_cache", False) and (settings.redis_url or "").strip():
            try:
                import redis as redis_lib
                _redis = redis_lib.from_url(settings.redis_url.strip(), decode_responses=True)
                logger.info("Starter cache: using Redis")
            except Exception as e:
                logger.warning("Starter cache: Redis unavailable, using in-memory: %s", e)
        self.cache = create_starter_cache(_redis)

        # Inicializar serviço LLM híbrido
        key = encryption_key or settings.encryption_key or "default-encryption-key-change-in-production"
        self.llm_service = HybridLLMService(db, key)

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

        # Ordenar e limitar por goal (domínio Starter)
        niches_sorted, subniches_sorted = sort_recommendations_by_goal(
            niches_with_score, subniches_with_score, goal,
            niche_limit=10, subniche_limit=15,
        )
        recommendations_data = {"niches": niches_sorted, "subniches": subniches_sorted}
        self.cache.set_recommendations(goal, country, time_available_hours, recommendations_data)
        return niches_sorted, subniches_sorted

    def get_niche_subniches(self, niche_id: int) -> List[SubnicheWithScore]:
        """Retorna subnichos de um nicho específico com seus scores.
        Inclui todos os subnichos do nicho; os que não tiverem score aparecem com score=None."""
        subniche_scores = self.subniche_score_repo.get_latest_by_niche_id(niche_id)
        subniches_with_score = []
        seen_subniche_ids = set()

        for score in subniche_scores:
            subniche = self.subniche_repo.get_by_id(score.subniche_id)
            if subniche:
                seen_subniche_ids.add(subniche.id)
                subniches_with_score.append(SubnicheWithScore(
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
                ))

        # Fallback: subnichos do nicho que ainda não têm score (ex.: novos no JSON, seed_scores não rodou)
        for subniche in self.subniche_repo.get_by_niche_id(niche_id):
            if subniche.id not in seen_subniche_ids:
                subniches_with_score.append(SubnicheWithScore(
                    id=subniche.id,
                    name=subniche.name,
                    description=subniche.description,
                    niche_id=subniche.niche_id,
                    created_at=subniche.created_at,
                    score=None,
                    competition_score=None,
                    growth_score=None,
                    monetization_score=None,
                    outlier_rate=None,
                    avg_vph=None,
                    score_calculated_at=None
                ))

        # Ordenação alfabética por nome (case-insensitive)
        return sorted(subniches_with_score, key=lambda x: (x.name or "").lower())

    def get_subniche_formats(self, subniche_id: int) -> List:
        """Retorna formatos de vídeo recomendados para um subnicho.
        Se o subnicho não tiver formatos próprios, usa os formatos do nicho pai."""
        from app.schemas.starter import VideoFormat

        formats = self.video_format_repo.get_by_subniche_id(subniche_id)
        if not formats:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if subniche:
                formats = self.video_format_repo.get_by_niche_id(subniche.niche_id)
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
        
        # Calcular métricas do plano (domínio Starter)
        estimated_videos = PlannerService.calculate_estimated_videos(
            request.period_days, request.time_available_hours
        )
        difficulty_level = PlannerService.calculate_difficulty_level(niche_score, subniche_score)
        success_probability = PlannerService.calculate_success_probability(
            niche_score, subniche_score, request.goal
        )

        format_type = request.format or "shorts"
        effort_type = request.effort or "30min"
        mode_type = request.mode or "viral"
        subniche_name = subniche.name if subniche else None
        # Meu Lançamento: 10 dias (9-18) com 3 vídeos/dia; cada dia começa vazio (ideias e roteiros gerados depois, por dia)
        days = [
            {"day": d, "ideas": [], "videos": []}
            for d in range(9, 19)
        ]
        milestones = PlannerService.build_milestones(request.period_days)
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

        # Vincular plano ao launch ativo (e state para legado)
        try:
            uid = str(user_id)
            self.launch_state_repo.set_content_plan(uid, str(created_plan.id))
            state = self.launch_state_repo.get_by_user_id(uid)
            if state and state.active_launch_id:
                launch = self.launch_repo.get_by_id(str(state.active_launch_id), uid)
                if launch:
                    launch.content_plan_id = created_plan.id
                    launch.niche_id = niche.id
                    launch.subniche_id = subniche.id if subniche else None
                    self.launch_repo.update(launch)
        except Exception as e:
            logger.warning("Could not link plan to launch: %s", e)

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
            "milestones": PlannerService.build_milestones(period_days),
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
        Status para fluxo: has_session (tem nicho), has_plan.
        Nicho exibido em Meu Lançamento vem do launch ativo (ou state legado).
        """
        uid_str = str(user_id)
        state = self.launch_state_repo.get_by_user_id(uid_str)
        plans = self.content_plan_repo.get_by_user_id(uid_str)
        has_plan = len(plans) > 0
        niche_id = None
        subniche_id = None
        selected_niche = None
        selected_subniche = None
        last_plan_id = str(plans[0].id) if plans else None

        # Prioridade 1: launch ativo (niche_id, subniche_id, content_plan_id)
        has_active_launch = False
        if state and state.active_launch_id:
            launch = self.launch_repo.get_by_id(str(state.active_launch_id), uid_str)
            if launch:
                has_active_launch = True
                if launch.niche_id is not None:
                    niche_id = int(launch.niche_id)
                    niche = self.niche_repo.get_by_id(niche_id)
                    if niche:
                        selected_niche = niche.name
                if launch.subniche_id is not None:
                    subniche_id = int(launch.subniche_id)
                    sub = self.subniche_repo.get_by_id(subniche_id)
                    if sub:
                        selected_subniche = sub.name
                if launch.content_plan_id:
                    last_plan_id = str(launch.content_plan_id)

        # Prioridade 2: state legado (user_launch_state.niche_id) — só se não tiver launch ativo
        if niche_id is None and not has_active_launch and state and state.niche_id is not None:
            niche_id = int(state.niche_id)
            subniche_id = int(state.subniche_id) if state.subniche_id is not None else None
            niche = self.niche_repo.get_by_id(niche_id)
            if niche:
                selected_niche = niche.name
            if subniche_id is not None:
                sub = self.subniche_repo.get_by_id(subniche_id)
                if sub:
                    selected_subniche = sub.name

        # Prioridade 3: último plano (quando não há launch ativo nem state explícito)
        if niche_id is None and not has_active_launch and has_plan:
            last = plans[0]
            niche_id = int(last.niche_id) if last.niche_id is not None else None
            subniche_id = int(last.subniche_id) if last.subniche_id is not None else None
            plan_data = json.loads(last.plan_json) if last.plan_json else {}
            selected_niche = plan_data.get("niche")
            selected_subniche = plan_data.get("subniche")

        has_session = niche_id is not None
        return {
            "has_session": has_session,
            "has_plan": has_plan,
            "session_id": last_plan_id,
            "selected_niche": selected_niche,
            "selected_subniche": selected_subniche,
            "last_plan_id": last_plan_id,
            "niche_id": niche_id,
            "subniche_id": subniche_id,
        }

    def get_user_plans(
        self, user_id: UUID, limit: Optional[int] = None, offset: int = 0
    ) -> tuple[List[ContentPlanSchema], int]:
        """Retorna planos de conteúdo do usuário com paginação opcional. Retorna (lista, total)."""
        total = self.content_plan_repo.count_by_user_id(str(user_id))
        plans = self.content_plan_repo.get_by_user_id(str(user_id), limit=limit, offset=offset)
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
        return result, total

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
        return PlannerService.build_day_variation(
            day_entry=day_entry,
            niche_name=niche_name,
            subniche_name=subniche_name,
            day_number=day_number,
        )

    def update_plan_day_content(
        self,
        plan_id: str,
        user_id: UUID,
        day_number: int,
        ideas: Optional[List[Dict[str, Any]]] = None,
        videos: Optional[List[Dict[str, Any]]] = None,
        modeling_metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Atualiza ideias e/ou vídeos de um dia (9-18) do plano. Retorna o day_entry atualizado ou None.
        modeling_metadata: quando ideias/roteiros foram modelados (reference_video_title, hook_style).
        """
        if day_number < 9 or day_number > 18:
            return None
        plan = self.content_plan_repo.get_by_id(plan_id)
        if not plan or str(plan.user_id) != str(user_id):
            return None
        plan_data = json.loads(plan.plan_json) if plan.plan_json else {}
        days = plan_data.get("days", [])
        # Meu Lançamento: days[0]=dia9, days[1]=dia10, ... (índice = day_number - 9)
        day_index = day_number - 9
        if day_index < 0 or day_index >= len(days):
            return None
        day_entry = days[day_index]
        if not isinstance(day_entry, dict):
            day_entry = {"day": day_number, "ideas": [], "videos": []}
            if day_index < len(days):
                days[day_index] = day_entry
        if ideas is not None:
            day_entry["ideas"] = ideas
        if videos is not None:
            day_entry["videos"] = videos
        if modeling_metadata:
            day_entry["reference_video_title"] = modeling_metadata.get("reference_video_title")
            day_entry["hook_style"] = modeling_metadata.get("hook_style")
            day_entry["modeled"] = True
        plan.plan_json = json.dumps(plan_data, ensure_ascii=False)
        self.content_plan_repo.update(plan)
        return day_entry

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

    def generate_one_video_idea(
        self,
        user_id: str,
        niche: str,
        subniche: str,
        niche_id: Optional[int] = None,
        subniche_id: Optional[int] = None,
        content_type: str = "vídeo",
        language: str = "pt-br",
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Gera uma ideia de vídeo por IA e persiste no banco (uma a uma, como o concorrente).
        Retorna a ideia salva + metadata da geração.
        """
        lang_instruction = (
            "Gere todo o conteúdo em português do Brasil."
            if language.startswith("pt") else
            "Generate all content in English."
        )
        prompt = f"""
{lang_instruction}

Gere exatamente UMA ideia viral para {content_type} sobre "{subniche}" no nicho de "{niche}".

Para essa única ideia, inclua:
1. Título: (um título atraente e clicável)
2. Descrição: (em 1-2 frases, por que esse vídeo engajaria a audiência e se encaixa no nicho)

Formato:
Título: <texto do título>
Descrição: <texto da descrição>
"""
        result = self.llm_service.generate_content(
            user_id=user_id,
            prompt=prompt.strip(),
            request_type="video_idea_one",
            provider=provider,
            model=model,
            max_tokens=400,
            temperature=0.9,
        )
        content = result.get("content", "")
        title, description = self._parse_one_idea(content)
        if not title:
            title = f"Ideia sobre {subniche}"

        idea = UserVideoIdea(
            user_id=UUID(user_id) if isinstance(user_id, str) else user_id,
            title=title[:500],
            description=description[:2000] if description else None,
            niche_id=niche_id,
            subniche_id=subniche_id,
        )
        saved = self.video_idea_repo.create(idea)
        return {
            "idea": {
                "id": str(saved.id),
                "title": saved.title,
                "description": saved.description,
                "niche_id": saved.niche_id,
                "subniche_id": saved.subniche_id,
                "selected_for_day": saved.selected_for_day,
                "created_at": saved.created_at.isoformat() if saved.created_at else None,
            },
            "metadata": {
                "provider": result.get("provider"),
                "model": result.get("model"),
                "tokens_used": result.get("tokens_used"),
                "cost_usd": result.get("cost_usd"),
            },
        }

    def _parse_one_idea(self, content: str) -> Tuple[str, Optional[str]]:
        """Extrai título e descrição do texto gerado pela IA."""
        title, description = "", None
        lines = [ln.strip() for ln in content.strip().split("\n") if ln.strip()]
        for line in lines:
            if line.lower().startswith("título:") or line.lower().startswith("title:"):
                title = line.split(":", 1)[1].strip()
            elif line.lower().startswith("descrição:") or line.lower().startswith("description:"):
                description = line.split(":", 1)[1].strip()
            elif re.match(r"^\d+\.\s*", line) and not title:
                title = re.sub(r"^\d+\.\s*", "", line)
        if not title and lines:
            title = lines[0][:500]
        return title[:500], (description[:2000] if description else None)

    def get_user_llm_configs(self, user_id: str) -> List[Dict[str, Any]]:
        """Retorna configurações LLM do usuário."""
        return self.llm_service.get_user_llm_configs(user_id)

    def get_llm_usage_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Retorna estatísticas de uso das LLMs do usuário."""
        return self.llm_service.get_usage_stats(user_id, days)
