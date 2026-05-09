"""API endpoints para Starter AI - recomendações e planos de conteúdo. Dados só do banco."""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Body, status
from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

from app.api.dependencies import get_current_user
from app.api.script_locale_access import resolve_and_check_script_locale
from app.models.user import User
from app.schemas.starter import (
    NicheWithScore, SubnicheWithScore, VideoFormat,
    RecommendationRequest, RecommendationResponse,
    ContentPlanGenerationRequest, ContentPlanGenerationResponse,
    ContentPlanStatusResponse,
    ProgressUpdateRequest, ProgressUpdateResponse,
    NichesResponse, NicheMatchFromSignalsRequest, NicheMatchFromSignalsResponse,
    SubnichesResponse, VideoFormatsResponse, ContentPlansResponse,
    NicheExampleChannelsResponse,
    NicheIntelligenceResponse,
    NicheRpmBenchmarkResponse,
    NicheScoreResponse, TopOutlierVideo, TopOutliersResponse,
    LaunchRoadmapResponse, LaunchRoadmapUpdateRequest, LaunchStateNicheRequest,
    LaunchCreateRequest, LaunchBootstrapFromChannelRequest, LaunchListItem, LaunchesListResponse,
    ChannelConfigChecklistResponse,
    VideoIdeaResponse, VideoIdeaGenerateRequest, VideoIdeaGenerateResponse, VideoIdeaSelectionUpdate,
    PlanDayUpdateRequest,
    KitDraftCreateRequest, KitDraftResponse,
)
from app.starter.application.use_cases import (
    GetNicheRankingUseCase,
    GetRecommendationsUseCase,
    GenerateContentPlanUseCase,
    GetSubnicheFormatsUseCase,
    UpdateUserProgressUseCase,
    GetNicheByIdUseCase,
    GetNicheIntelligenceUseCase,
    GetSubnicheIntelligenceUseCase,
    GetNicheSubnichesUseCase,
    GetNicheScoreUseCase,
    GetSubnicheTopOutliersUseCase,
    GetContentPlanStatusUseCase,
    GetUserContentPlansUseCase,
    GetContentPlanByIdUseCase,
    DeleteContentPlanUseCase,
    GenerateDayVariationUseCase,
    UpdatePlanDayContentUseCase,
    ClassifyVideoUseCase,
    GetPlanProgressUseCase,
    BatchClassifyVideosUseCase,
    GetClassifierStatsUseCase,
    GetCacheStatsUseCase,
    ClearRecommendationCacheUseCase,
    GenerateVideoScriptUseCase,
    GenerateVideoTitlesUseCase,
    GenerateContentIdeasUseCase,
    GetUserLlmConfigsUseCase,
    GetLlmUsageStatsUseCase,
    GetLaunchRoadmapUseCase,
    UpdateLaunchRoadmapTaskUseCase,
    GetChannelConfigChecklistUseCase,
    GenerateVideoIdeasUseCase,
    ListVideoIdeasUseCase,
    SetVideoIdeaSelectionUseCase,
)
from app.core.database import get_db
from app.models.thumbnail_history import ThumbnailHistory
from app.repositories.niche_repository import UserLaunchStateRepository, UserLaunchRepository, UserLaunchProgressRepository
from app.schemas.starter import LaunchCreateRequest, LaunchUpdateRequest, LaunchesListResponse, LaunchListItem
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/starter", tags=["starter"])


@router.get("/script-locales")
def get_script_locales(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Idiomas habilitados para roteiro/canal (globais + filtro do admin)."""
    _ = current_user
    from app.services.platform_settings_service import get_effective_script_locale_catalog

    return {"locales": get_effective_script_locale_catalog(db)}


@router.get("/niches", response_model=NichesResponse)
def get_niches(
    limit: int = Query(20, ge=1, le=200),
    sort_by: str = Query("score", pattern="^(score|growth|monetization|competition|name)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista nichos disponíveis com seus scores de oportunidade.

    - **limit**: número máximo de nichos retornados
    - **sort_by**: campo de ordenação (score, growth, monetization, competition, name)
    - **order**: ordem (asc, desc)
    """
    use_case = GetNicheRankingUseCase(db)
    return use_case.execute(limit=limit, sort_by=sort_by, order=order)


@router.post("/niches/match-from-signals", response_model=NicheMatchFromSignalsResponse)
def match_niche_from_signals(
    body: NicheMatchFromSignalsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Sugere nicho e opcionalmente subnicho comparando título do canal, pilares e títulos de vídeos
    contra **todo** o catálogo (nomes e descrições), com similaridade lexical genérica (tokens + trigramas).
    Se não houver relação textual, usa o nicho com maior score de oportunidade (`opportunity_fallback`).
    """
    from app.services.niche_match_signals import match_niche_subniche_from_signals
    from app.services.niche_match_llm_refine import refine_niche_match_with_llm

    topics = [(x or "").strip() for x in getattr(body, "topic_categories", []) if (x or "").strip()]
    pillars = [(x or "").strip() for x in body.pillar_labels if (x or "").strip()]
    titles = [(x or "").strip() for x in body.sample_titles if (x or "").strip()]
    descriptions = [(x or "").strip() for x in getattr(body, "sample_descriptions", []) if (x or "").strip()]

    out = match_niche_subniche_from_signals(
        db,
        channel_title=(body.channel_title or "").strip(),
        channel_description=(getattr(body, "channel_description", "") or "").strip(),
        topic_categories=topics,
        pillar_labels=pillars,
        sample_titles=titles,
        sample_descriptions=descriptions,
        extra_primary_labels=None,
    )
    if not out:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="É preciso pelo menos título do canal, pilares ou títulos de vídeo para sugerir nicho.",
        )

    out, refined = refine_niche_match_with_llm(
        db,
        str(current_user.id),
        channel_title=(body.channel_title or "").strip(),
        channel_description=(getattr(body, "channel_description", "") or "").strip(),
        topic_categories=topics,
        pillar_labels=pillars,
        sample_titles=titles,
        sample_descriptions=descriptions,
        extra_primary_labels=None,
        out=out,
        candidate_limit=18,
        # Mesmo pipeline que bootstrap-from-channel: lexical sozinho erra (PT vs catálogo EN);
        # LLM escolhe entre candidatos do catálogo.
        prefer_llm=True,
    )

    out["refined_by_llm"] = refined
    c_raw = out.get("confidence", 0.0)
    if isinstance(c_raw, (int, float)):
        out["confidence"] = float(c_raw)
    elif isinstance(c_raw, dict):
        v = c_raw.get("parsedValue", c_raw.get("source", 0))
        try:
            out["confidence"] = float(v) if v is not None else 0.0
        except (TypeError, ValueError):
            out["confidence"] = 0.0
    else:
        try:
            out["confidence"] = float(c_raw)
        except (TypeError, ValueError):
            out["confidence"] = 0.0
    return NicheMatchFromSignalsResponse(**out)


@router.get("/niches/example-channels", response_model=NicheExampleChannelsResponse)
def get_niche_example_channels(
    niche: str = Query(..., min_length=1, description="Niche or subniche name (English, from DB)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns example channels from DB (no JSON). Lookup by niche or subniche name."""
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository
    name = (niche or "").strip()
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    channels: List[str] = []
    # Try Niche first
    n = niche_repo.get_by_name(name)
    if n and n.example_channels:
        try:
            data = json.loads(n.example_channels)
            if isinstance(data, list):
                channels = [c.get("url") or c if isinstance(c, str) else str(c) for c in data]
        except (TypeError, json.JSONDecodeError):
            pass
    if not channels:
        sub = subniche_repo.get_by_name(name)
        if sub and sub.example_channels:
            try:
                data = json.loads(sub.example_channels)
                if isinstance(data, list):
                    channels = [c.get("url") or c if isinstance(c, str) else str(c) for c in data]
            except (TypeError, json.JSONDecodeError):
                pass
    return NicheExampleChannelsResponse(niche=name, example_channels=channels)


@router.get("/niches/rpm-benchmark", response_model=NicheRpmBenchmarkResponse)
def get_niche_rpm_benchmark(
    niche: str = Query(..., min_length=1, description="Niche or subniche name (English, from DB)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns RPM from DB (no JSON). Lookup by niche or subniche name."""
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository
    name = (niche or "").strip()
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    rpm_usd = 0.0
    category = None
    n = niche_repo.get_by_name(name)
    if n and n.rpm_benchmark is not None:
        rpm_usd = float(n.rpm_benchmark)
        category = n.category
    if rpm_usd == 0.0:
        sub = subniche_repo.get_by_name(name)
        if sub and sub.rpm_benchmark is not None:
            rpm_usd = float(sub.rpm_benchmark)
            if sub.niche_id:
                parent = niche_repo.get_by_id(sub.niche_id)
                if parent:
                    category = parent.name
    return NicheRpmBenchmarkResponse(niche=name, rpm_usd=rpm_usd, category=category)


@router.get("/niche-intelligence/{niche_id}", response_model=NicheIntelligenceResponse)
def get_niche_intelligence(
    niche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o pacote de inteligência do nicho para o Wizard: RPM, canais de exemplo e regras de otimização (do banco).
    """
    use_case = GetNicheIntelligenceUseCase(db)
    return use_case.execute(niche_id)


@router.get("/subniche-intelligence/{subniche_id}", response_model=NicheIntelligenceResponse)
def get_subniche_intelligence(
    subniche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o pacote de inteligência do subnicho (RPM, canais de exemplo) para o Wizard.
    Use quando o usuário escolheu um subnicho no passo 5.
    """
    use_case = GetSubnicheIntelligenceUseCase(db)
    return use_case.execute(subniche_id)


@router.get("/launch-roadmap", response_model=LaunchRoadmapResponse)
def get_launch_roadmap(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o roadmap de 21 dias (Meu Lançamento) com o progresso persistido do usuário.
    """
    use_case = GetLaunchRoadmapUseCase(db)
    return use_case.execute(current_user.id)


@router.patch("/launch-roadmap")
def update_launch_roadmap_task(
    body: LaunchRoadmapUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atualiza o status de uma tarefa do roadmap (pending | completed | skipped).
    Aceita também task_id do checklist de configuração do canal (channel_config_*).
    """
    from app.shared.exceptions import ValidationError
    try:
        use_case = UpdateLaunchRoadmapTaskUseCase(db)
        use_case.execute(current_user.id, body)
        return {"ok": True}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.message or str(e))
    except Exception as e:
        logger.exception("update_launch_roadmap_task failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/channel-config-checklist", response_model=ChannelConfigChecklistResponse)
def get_channel_config_checklist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o checklist de configuração do canal com progresso do usuário.
    Cada item pode ter subitens; marque via PATCH /launch-roadmap com task_id do item/subitem.
    """
    use_case = GetChannelConfigChecklistUseCase(db)
    return use_case.execute(current_user.id)


@router.patch("/launch-state")
def update_launch_state_niche(
    body: LaunchStateNicheRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Salva a escolha de nicho/subnicho do usuário (wizard). Não gera plano de conteúdo.
    Se o usuário já tiver um plano vinculado, atualiza o nicho do plano também (refazer o start).
    Também atualiza plan_json com os nomes corretos para evitar Kit Viral exibir nicho errado.
    """
    state_repo = UserLaunchStateRepository(db)
    state = state_repo.set_niche(str(current_user.id), body.niche_id, body.subniche_id)
    if state and state.content_plan_id:
        try:
            from app.repositories.niche_repository import ContentPlanRepository, NicheRepository, SubnicheRepository
            plan_repo = ContentPlanRepository(db)
            niche_repo = NicheRepository(db)
            subniche_repo = SubnicheRepository(db)
            plan = plan_repo.get_by_id(str(state.content_plan_id))
            if plan and str(plan.user_id) == str(current_user.id):
                plan.niche_id = body.niche_id
                plan.subniche_id = body.subniche_id
                niche = niche_repo.get_by_id(body.niche_id)
                subniche = subniche_repo.get_by_id(body.subniche_id) if body.subniche_id else None
                if plan.plan_json and niche:
                    plan_data = json.loads(plan.plan_json)
                    plan_data["niche"] = niche.name
                    plan_data["subniche"] = subniche.name if subniche else niche.name
                    plan.plan_json = json.dumps(plan_data, ensure_ascii=False)
                plan_repo.update(plan)
        except Exception:
            pass
    return {"ok": True}


@router.post("/launch-state/reset")
def reset_launch_state(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Reseta o lançamento atual: limpa nicho, plano e todo o progresso das etapas.
    Permite recomeçar do zero. O frontend deve confirmar antes de chamar.
    """
    state_repo = UserLaunchStateRepository(db)
    state_repo.reset_niche_and_plan(str(current_user.id))
    return {"ok": True}


# --- Validação Dia 1 (Magic Score, Outliers, Favoritos) ---
class OutlierFavoriteMetadata(BaseModel):
    title: str | None = None
    title_translated: str | None = None  # Tradução do título (ex: EN -> PT-BR para exibição)
    thumbnail_url: str | None = None
    channel_title: str | None = None
    view_count_text: str | None = None
    published_time_text: str | None = None


class GenerateDayIdeasModeling(BaseModel):
    """Corpo de POST …/generate-ideas: só referência + gancho (sem max_words — limite é só para roteiros)."""
    model_config = ConfigDict(extra="ignore")
    reference_video_id: str | None = None
    reference_video_title: str | None = None
    hook_style: str | None = None


class GenerateDayModelingContext(BaseModel):
    """Contexto de modelagem para geração de roteiros por dia (inclui max_words)."""
    reference_video_id: str | None = None
    reference_video_title: str | None = None
    hook_style: str | None = None
    max_words: int | None = None
    video_index: int | None = None
    llm_config_id: str | None = None
    use_platform_runpod: bool = False


@router.get("/launches/{launch_id}/outlier-favorites")
def list_outlier_favorites(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista vídeos favoritos do usuário para o lançamento."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    fav_repo = OutlierFavoriteRepository(db)
    items = fav_repo.list_by_launch(str(current_user.id), launch_id)
    return {
        "videos": [
            {
                "video_id": f.video_id,
                "title": f.title,
                "title_translated": getattr(f, "title_translated", None),
                "thumbnail_url": f.thumbnail_url,
                "channel_title": f.channel_title,
                "view_count_text": f.view_count_text,
                "published_time_text": f.published_time_text,
            }
            for f in items
        ]
    }


@router.post("/launches/{launch_id}/outlier-favorites/{video_id}")
def toggle_outlier_favorite(
    launch_id: str,
    video_id: str,
    meta: OutlierFavoriteMetadata = OutlierFavoriteMetadata(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alterna favorito de vídeo outlier. Aceita metadados opcionais no body. Retorna { is_favorited: bool }."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository
    from app.api.llm import translate_text_for_user

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    fav_repo = OutlierFavoriteRepository(db)
    # Ao adicionar: se mercado nacional e título em outro idioma, traduzir para exibição
    title_translated = meta.title_translated
    existing = fav_repo.list_by_launch(str(current_user.id), launch_id)
    is_currently_fav = any(f.video_id == video_id[:16] for f in existing)
    if not is_currently_fav and (getattr(launch, "script_locale", None) or "pt-BR").upper().startswith("PT"):
        if meta.title and not title_translated:
            title_translated = translate_text_for_user(db, str(current_user.id), meta.title, "pt-BR")
    is_fav = fav_repo.toggle(
        str(current_user.id), launch_id, video_id[:16],
        title=meta.title, title_translated=title_translated,
        thumbnail_url=meta.thumbnail_url,
        channel_title=meta.channel_title, view_count_text=meta.view_count_text,
        published_time_text=meta.published_time_text,
    )
    return {"is_favorited": is_fav}


@router.get("/launches/{launch_id}/keyword-favorites")
def list_keyword_favorites(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista keywords favoritadas para o lançamento."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import KeywordFavoriteRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    fav_repo = KeywordFavoriteRepository(db)
    favorites = fav_repo.get_favorited_keywords(str(current_user.id), launch_id)
    return {
        "keywords": [
            {
                "keyword": f.keyword,
                "volume_score": f.volume_score,
                "trend": f.trend,
                "frequency": f.frequency,
                "trends_score": f.trends_score,
            }
            for f in favorites
        ]
    }


class KeywordFavoriteRequest(BaseModel):
    keyword: str
    volume_score: int | None = None
    trend: str | None = None
    frequency: int | None = None
    trends_score: int | None = None


@router.post("/launches/{launch_id}/keyword-favorites")
def toggle_keyword_favorite(
    launch_id: str,
    body: KeywordFavoriteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alterna favorito de keyword. Retorna { is_favorited: bool }."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import KeywordFavoriteRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    fav_repo = KeywordFavoriteRepository(db)
    is_fav = fav_repo.toggle(
        str(current_user.id), launch_id, body.keyword,
        volume_score=body.volume_score,
        trend=body.trend,
        frequency=body.frequency,
        trends_score=body.trends_score,
    )
    return {"is_favorited": is_fav}


@router.get("/launches/{launch_id}/validation-progress")
def get_validation_progress(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna progresso da validação Dia 1: alert_viewed, keyword_favorites_count, favorites_count (outliers)."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import KeywordFavoriteRepository, OutlierFavoriteRepository, ValidationProgressRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    val_repo = ValidationProgressRepository(db)
    fav_repo = OutlierFavoriteRepository(db)
    kw_fav_repo = KeywordFavoriteRepository(db)
    progress = val_repo.get_or_create(launch_id)
    favorites_count = fav_repo.count_by_launch(launch_id, str(current_user.id))
    keyword_favorites_count = kw_fav_repo.count_by_launch(launch_id, str(current_user.id))
    return {
        "alert_viewed": progress.alert_viewed,
        "searches_count": progress.searches_count,
        "favorites_count": favorites_count,
        "keyword_favorites_count": keyword_favorites_count,
    }


@router.post("/launches/{launch_id}/validation-progress/alert-viewed")
def mark_alert_viewed(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Marca o alerta de nichos proibidos como visualizado (Tarefa 1.1)."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import ValidationProgressRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    val_repo = ValidationProgressRepository(db)
    val_repo.mark_alert_viewed(launch_id)
    return {"ok": True}


@router.post("/launches/{launch_id}/validation-progress/increment-search")
def increment_validation_search(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Incrementa contador de buscas no Explorador (Tarefa 1.2). Chamar ao aplicar busca."""
    from app.repositories.niche_repository import UserLaunchRepository
    from app.repositories.outlier_favorite_repository import ValidationProgressRepository

    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    val_repo = ValidationProgressRepository(db)
    count = val_repo.increment_searches(launch_id)
    return {"searches_count": count}


# --- Múltiplos lançamentos ---
@router.get("/launches", response_model=LaunchesListResponse)
def list_launches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista todos os lançamentos do usuário com id, nome, nicho e data.
    Inclui qual é o lançamento ativo.
    """
    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)
    progress_repo = UserLaunchProgressRepository(db)
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository
    from app.starter.application.launch_roadmap_structure import ROADMAP_TASKS_FLAT

    launches = launch_repo.list_by_user(str(current_user.id))
    state = state_repo.get_by_user_id(str(current_user.id))
    active_id = str(state.active_launch_id) if state and state.active_launch_id else None

    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    total_tasks = len(ROADMAP_TASKS_FLAT)
    task_ids = {t["task_id"] for t in ROADMAP_TASKS_FLAT}

    items = []
    for launch in launches:
        niche_name = None
        subniche_name = None
        if launch.niche_id:
            niche = niche_repo.get_by_id(launch.niche_id)
            if niche:
                niche_name = niche.name
        if launch.subniche_id:
            subniche = subniche_repo.get_by_id(launch.subniche_id)
            if subniche:
                subniche_name = subniche.name

        progress_rows = progress_repo.get_by_launch_id(str(launch.id))
        completed = sum(1 for r in progress_rows if r.status == "completed" and r.task_id in task_ids)
        pct = round((completed / total_tasks) * 100) if total_tasks else 0
        if pct >= 100:
            status = "completed"
        elif pct > 0:
            status = "in_progress"
        else:
            status = "not_started"

        tm = (getattr(launch, "target_market", "BR") or "BR").upper()
        content_plan_id = str(launch.content_plan_id) if getattr(launch, "content_plan_id", None) else None
        opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
        if not isinstance(opt_channel_ids, list):
            opt_channel_ids = []
        items.append(LaunchListItem(
            id=str(launch.id),
            name=launch.name or "Meu lançamento",
            niche_id=launch.niche_id,
            niche_name=niche_name,
            subniche_id=launch.subniche_id,
            subniche_name=subniche_name,
            content_plan_id=content_plan_id,
            target_market=tm,
            script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
            suggested_global_seed_keywords=[],  # preencher apenas com fonte real (tendências BR/Global)
            optimizer_channel_ids=opt_channel_ids,
            created_at=launch.created_at,
            is_active=(str(launch.id) == active_id),
            is_archived=bool(launch.is_archived),
            status=status,
            progress_percentage=min(100, pct),
        ))

    from app.models.user import PLAN_LAUNCH_LIMITS
    plan = (current_user.subscription_plan or "starter").lower()
    plan_limit = PLAN_LAUNCH_LIMITS.get(plan, 1)
    active_count = launch_repo.count_active(str(current_user.id))

    return LaunchesListResponse(
        launches=items,
        active_launch_id=active_id,
        plan_limit=plan_limit,
        active_count=active_count,
    )


@router.post("/launches", response_model=LaunchListItem)
def create_launch(
    body: LaunchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Cria um novo lançamento com nome opcional.
    Verifica limite de slots do plano antes de criar.
    Retorna HTTP 402 com error_code LAUNCH_LIMIT_EXCEEDED se o limite for atingido.
    """
    from app.models.user import PLAN_LAUNCH_LIMITS
    from app.schemas.starter import LaunchLimitExceededError

    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository

    # Verificar limite de slots
    plan = (current_user.subscription_plan or "starter").lower()
    limit = PLAN_LAUNCH_LIMITS.get(plan, 1)
    current_count = launch_repo.count_active(str(current_user.id))

    if current_count >= limit:
        upgrade_map = {"starter": "creator", "creator": "pro"}
        upgrade_to = upgrade_map.get(plan)
        raise HTTPException(
            status_code=402,
            detail=LaunchLimitExceededError(
                plan=plan,
                limit=limit,
                current=current_count,
                upgrade_to=upgrade_to,
            ).model_dump(),
        )

    opt_ids = getattr(body, "optimizer_channel_ids", None)
    if opt_ids is not None and not isinstance(opt_ids, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="optimizer_channel_ids deve ser uma lista de strings.",
        )

    name = (body.name or "Meu lançamento").strip() or "Meu lançamento"
    raw = (body.target_market or "BR").upper()
    target_market = raw if raw in ("BR", "GLOBAL") else "BR"
    script_locale = body.script_locale
    if not script_locale:
        script_locale = "en-US" if target_market == "GLOBAL" else "pt-BR"
    script_locale = resolve_and_check_script_locale(db, script_locale, default="pt-BR")
    launch = launch_repo.create(str(current_user.id), name[:200], target_market=target_market, script_locale=script_locale)
    state_repo.set_active_launch(str(current_user.id), str(launch.id))

    if opt_ids and isinstance(opt_ids, list):
        launch.optimizer_channel_ids = [x.strip() for x in opt_ids if (x or "").strip()]
    db.commit()
    db.refresh(launch)

    niche_name = None
    subniche_name = None
    if launch.niche_id:
        niche_repo = NicheRepository(db)
        niche = niche_repo.get_by_id(launch.niche_id)
        if niche:
            niche_name = niche.name
    if launch.subniche_id:
        subniche_repo = SubnicheRepository(db)
        subniche = subniche_repo.get_by_id(launch.subniche_id)
        if subniche:
            subniche_name = subniche.name

    tm = (getattr(launch, "target_market", "BR") or "BR").upper()
    opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
    if not isinstance(opt_channel_ids, list):
        opt_channel_ids = []
    return LaunchListItem(
        id=str(launch.id),
        name=launch.name or "Meu lançamento",
        niche_id=launch.niche_id,
        niche_name=niche_name,
        subniche_id=launch.subniche_id,
        subniche_name=subniche_name,
        content_plan_id=None,
        target_market=tm,
        script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
        suggested_global_seed_keywords=[],
        optimizer_channel_ids=opt_channel_ids,
        created_at=launch.created_at,
        is_active=True,
        is_archived=False,
        status="not_started",
        progress_percentage=0,
    )


@router.post("/launches/bootstrap-from-channel", response_model=LaunchListItem)
async def bootstrap_launch_from_channel(
    body: LaunchBootstrapFromChannelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Cria um lançamento completo a partir de um canal:
    - resolve canal_id
    - modela (Raio-X)
    - sugere nicho (match-from-signals)
    - cria launch com optimizer_channel_ids + niche/subniche
    """
    from app.models.user import PLAN_LAUNCH_LIMITS
    from app.schemas.starter import LaunchLimitExceededError
    from app.services.channel_model_service import (
        resolve_channel_input,
        get_channel_info,
        get_channel_top_videos,
        aggregate_topics,
        youtube_video_category_primary_hints,
    )
    from app.utils.youtube_api import get_user_youtube_api_key
    from app.services.niche_match_signals import match_niche_subniche_from_signals
    from app.services.niche_match_llm_refine import refine_niche_match_with_llm
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository

    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)

    # slots
    plan = (current_user.subscription_plan or "starter").lower()
    limit = PLAN_LAUNCH_LIMITS.get(plan, 1)
    current_count = launch_repo.count_active(str(current_user.id))
    if current_count >= limit:
        upgrade_map = {"starter": "creator", "creator": "pro"}
        upgrade_to = upgrade_map.get(plan)
        raise HTTPException(
            status_code=402,
            detail=LaunchLimitExceededError(
                plan=plan,
                limit=limit,
                current=current_count,
                upgrade_to=upgrade_to,
            ).model_dump(),
        )

    api_key = get_user_youtube_api_key(db, current_user)
    channel_id = resolve_channel_input(body.channel_url_or_id, api_key)
    ch_info = await get_channel_info(channel_id, api_key)
    videos = await get_channel_top_videos(channel_id, api_key, max_results=50, published_after_days=180)
    pillars = aggregate_topics(videos, top_n=3)

    merged_topics: list[str] = []
    for t in ch_info.get("topic_categories") or []:
        s = (t or "").strip()
        if s:
            merged_topics.append(s)
    for v in videos:
        for t in v.get("topic_categories") or []:
            s = (t or "").strip()
            if s:
                merged_topics.append(s)
    merged_topics = list(dict.fromkeys(merged_topics))

    cat_hints = youtube_video_category_primary_hints(videos)

    pillar_labels = [(p.get("topic_label") or "").strip() for p in pillars if (p.get("topic_label") or "").strip()]
    sample_titles = [(v.get("title") or "").strip() for v in videos if (v.get("title") or "").strip()][:40]
    sample_descriptions = [(v.get("description") or "").strip() for v in videos if (v.get("description") or "").strip()][
        :40
    ]
    ch_title = (ch_info.get("title") or "").strip()
    ch_desc = (ch_info.get("description") or "").strip()

    # match nicho (server-side) + refinamento LLM (bootstrap sempre reavalia candidatos)
    out = match_niche_subniche_from_signals(
        db,
        channel_title=ch_title,
        channel_description=ch_desc,
        topic_categories=merged_topics,
        pillar_labels=pillar_labels,
        sample_titles=sample_titles,
        sample_descriptions=sample_descriptions,
        extra_primary_labels=cat_hints or None,
    )
    if out:
        out, _refined = refine_niche_match_with_llm(
            db,
            str(current_user.id),
            channel_title=ch_title,
            channel_description=ch_desc,
            topic_categories=merged_topics,
            pillar_labels=pillar_labels,
            sample_titles=sample_titles,
            sample_descriptions=sample_descriptions,
            extra_primary_labels=cat_hints or None,
            out=out,
            candidate_limit=18,
            prefer_llm=True,
        )

    raw = (body.target_market or "BR").upper()
    target_market = raw if raw in ("BR", "GLOBAL") else "BR"
    script_locale = "en-US" if target_market == "GLOBAL" else "pt-BR"
    script_locale = resolve_and_check_script_locale(db, script_locale, default=script_locale)
    if body.name and body.name.strip():
        name = body.name.strip()[:200]
    else:
        base = (ch_info.get("title") or "Canal").strip() or "Canal"
        name = f"Lançamento: {base}"[:200]

    launch = launch_repo.create(str(current_user.id), name, target_market=target_market, script_locale=script_locale)
    if out:
        launch.niche_id = out.get("niche_id")
        launch.subniche_id = out.get("subniche_id")
    launch.optimizer_channel_ids = [channel_id]
    db.commit()
    db.refresh(launch)
    state_repo.set_active_launch(str(current_user.id), str(launch.id))

    niche_name = None
    subniche_name = None
    try:
        if launch.niche_id:
            niche = NicheRepository(db).get_by_id(launch.niche_id)
            if niche:
                niche_name = niche.name
        if launch.subniche_id:
            sub = SubnicheRepository(db).get_by_id(launch.subniche_id)
            if sub:
                subniche_name = sub.name
    except Exception:
        pass

    tm = (getattr(launch, "target_market", "BR") or "BR").upper()
    opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
    if not isinstance(opt_channel_ids, list):
        opt_channel_ids = []
    return LaunchListItem(
        id=str(launch.id),
        name=launch.name or "Meu lançamento",
        niche_id=launch.niche_id,
        niche_name=niche_name,
        subniche_id=launch.subniche_id,
        subniche_name=subniche_name,
        content_plan_id=None,
        target_market=tm,
        script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
        suggested_global_seed_keywords=[],
        optimizer_channel_ids=opt_channel_ids,
        created_at=launch.created_at,
        is_active=True,
        is_archived=False,
        status="not_started",
        progress_percentage=0,
    )


@router.patch("/launches/{launch_id}/archive", response_model=LaunchListItem)
def archive_launch(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Arquiva um lançamento, liberando o slot do plano.
    Um lançamento arquivado não conta no limite de slots.
    """
    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)

    launch = launch_repo.archive(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")

    # Se era o ativo, remove referência
    state = state_repo.get_by_user_id(str(current_user.id))
    if state and state.active_launch_id and str(state.active_launch_id) == launch_id:
        state.active_launch_id = None
        db.commit()

    tm = (getattr(launch, "target_market", "BR") or "BR").upper()
    opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
    if not isinstance(opt_channel_ids, list):
        opt_channel_ids = []
    return LaunchListItem(
        id=str(launch.id),
        name=launch.name or "Meu lançamento",
        niche_id=launch.niche_id,
        niche_name=None,
        subniche_id=launch.subniche_id,
        subniche_name=None,
        content_plan_id=str(launch.content_plan_id) if launch.content_plan_id else None,
        target_market=tm,
        script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
        suggested_global_seed_keywords=[],
        optimizer_channel_ids=opt_channel_ids,
        created_at=launch.created_at,
        is_active=False,
        is_archived=True,
        status="not_started",
        progress_percentage=0,
    )


@router.patch("/launches/{launch_id}/unarchive", response_model=LaunchListItem)
def unarchive_launch(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Desarquiva um lançamento (somente plano Pro). Respeita limite de slots do plano."""
    from app.models.user import PLAN_LAUNCH_LIMITS
    from app.schemas.starter import LaunchLimitExceededError

    plan = (current_user.subscription_plan or "starter").lower()
    if plan not in ("pro", "enterprise"):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "code": "LAUNCH_UNARCHIVE_PRO_REQUIRED",
                "message": "Desarquivar lançamentos está disponível apenas nos planos Pro e Enterprise.",
                "upgrade_to": "pro",
            },
        )

    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)

    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")
    if not bool(getattr(launch, "is_archived", False)):
        raise HTTPException(status_code=400, detail="Este lançamento já está ativo.")

    limit = PLAN_LAUNCH_LIMITS.get(plan, 1)
    current_active = launch_repo.count_active(str(current_user.id))
    if current_active >= limit:
        raise HTTPException(
            status_code=402,
            detail=LaunchLimitExceededError(
                plan=plan,
                limit=limit,
                current=current_active,
                upgrade_to=None,
            ).model_dump(),
        )

    launch = launch_repo.unarchive(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")

    # se não houver ativo, pode manter como está; não torna ativo automaticamente
    state = state_repo.get_by_user_id(str(current_user.id))
    active_id = str(state.active_launch_id) if state and state.active_launch_id else None

    tm = (getattr(launch, "target_market", "BR") or "BR").upper()
    opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
    if not isinstance(opt_channel_ids, list):
        opt_channel_ids = []
    return LaunchListItem(
        id=str(launch.id),
        name=launch.name or "Meu lançamento",
        niche_id=launch.niche_id,
        niche_name=None,
        subniche_id=launch.subniche_id,
        subniche_name=None,
        content_plan_id=str(launch.content_plan_id) if launch.content_plan_id else None,
        target_market=tm,
        script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
        suggested_global_seed_keywords=[],
        optimizer_channel_ids=opt_channel_ids,
        created_at=launch.created_at,
        is_active=(str(launch.id) == active_id),
        is_archived=False,
        status="not_started",
        progress_percentage=0,
    )


@router.delete("/launches/{launch_id}")
def delete_launch(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Deleta um lançamento permanentemente (irreversível).
    Remove também progresso e favoritos ligados ao launch.
    """
    from app.repositories.outlier_favorite_repository import (
        OutlierFavoriteRepository,
        KeywordFavoriteRepository,
        ValidationProgressRepository,
    )

    launch_repo = UserLaunchRepository(db)
    state_repo = UserLaunchStateRepository(db)
    progress_repo = UserLaunchProgressRepository(db)

    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado.")
    if not bool(getattr(launch, "is_archived", False)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Só é possível deletar lançamentos arquivados.",
        )

    # Se era o ativo, remove referência antes de apagar
    state = state_repo.get_by_user_id(str(current_user.id))
    if state and state.active_launch_id and str(state.active_launch_id) == launch_id:
        state.active_launch_id = None
        state.content_plan_id = None
        state.niche_id = None
        state.subniche_id = None
        db.commit()

    # Limpar dados vinculados (além do CASCADE)
    try:
        progress_repo.delete_all_by_launch_id(launch_id)
    except Exception:
        pass
    try:
        OutlierFavoriteRepository(db).delete_all_by_launch_id(launch_id)
    except Exception:
        pass
    try:
        KeywordFavoriteRepository(db).delete_all_by_launch_id(launch_id)
    except Exception:
        pass
    try:
        ValidationProgressRepository(db).delete_by_launch_id(launch_id)
    except Exception:
        pass

    launch_repo.delete(launch)
    return {"ok": True, "deleted_launch_id": launch_id}


@router.patch("/launches/{launch_id}/active")
def set_active_launch(
    launch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Define o lançamento ativo do usuário.
    O launch_id deve pertencer ao usuário.
    """
    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")
    state_repo = UserLaunchStateRepository(db)
    state_repo.set_active_launch(str(current_user.id), launch_id)
    return {"ok": True, "active_launch_id": launch_id}


@router.patch("/launches/{launch_id}", response_model=LaunchListItem)
def update_launch(
    launch_id: str,
    body: LaunchUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atualiza dados do lançamento (nome, nicho, subnicho).
    O launch_id deve pertencer ao usuário.
    """
    launch_repo = UserLaunchRepository(db)
    from app.repositories.niche_repository import NicheRepository

    launch = launch_repo.get_by_id(launch_id, str(current_user.id))
    if not launch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lançamento não encontrado")

    if body.name is not None:
        launch.name = (body.name or "Meu lançamento").strip()[:200] or "Meu lançamento"
    if body.niche_id is not None:
        launch.niche_id = body.niche_id
    if body.subniche_id is not None:
        launch.subniche_id = body.subniche_id
    if body.target_market is not None:
        launch.target_market = body.target_market.upper() if body.target_market.upper() in ("BR", "GLOBAL") else launch.target_market
        if body.script_locale is None:
            cand = "en-US" if (body.target_market or "").upper() == "GLOBAL" else "pt-BR"
            launch.script_locale = resolve_and_check_script_locale(db, cand, default=cand)
    if body.script_locale is not None:
        launch.script_locale = resolve_and_check_script_locale(db, body.script_locale, default="pt-BR")
    if body.optimizer_channel_ids is not None:
        launch.optimizer_channel_ids = body.optimizer_channel_ids

    launch_repo.update(launch)

    # Sincronizar state se este for o launch ativo
    state_repo = UserLaunchStateRepository(db)
    state = state_repo.get_by_user_id(str(current_user.id))
    if state and state.active_launch_id and str(state.active_launch_id) == launch_id:
        if body.niche_id is not None:
            state.niche_id = body.niche_id
        if body.subniche_id is not None:
            state.subniche_id = body.subniche_id
        if body.niche_id is not None or body.subniche_id is not None:
            state.updated_at = datetime.now(timezone.utc)
            db.commit()

    niche_name = None
    subniche_name = None
    if launch.niche_id:
        niche_repo = NicheRepository(db)
        niche = niche_repo.get_by_id(launch.niche_id)
        if niche:
            niche_name = niche.name
    if launch.subniche_id:
        from app.repositories.niche_repository import SubnicheRepository
        subniche_repo = SubnicheRepository(db)
        subniche = subniche_repo.get_by_id(launch.subniche_id)
        if subniche:
            subniche_name = subniche.name

    state = UserLaunchStateRepository(db).get_by_user_id(str(current_user.id))
    active_id = str(state.active_launch_id) if state and state.active_launch_id else None

    from app.starter.application.launch_roadmap_structure import ROADMAP_TASKS_FLAT
    progress_repo = UserLaunchProgressRepository(db)
    progress_rows = progress_repo.get_by_launch_id(launch_id)
    task_ids = {t["task_id"] for t in ROADMAP_TASKS_FLAT}
    total_tasks = len(ROADMAP_TASKS_FLAT)
    completed = sum(1 for r in progress_rows if r.status == "completed" and r.task_id in task_ids)
    pct = round((completed / total_tasks) * 100) if total_tasks else 0
    status = "completed" if pct >= 100 else ("in_progress" if pct > 0 else "not_started")

    tm = (getattr(launch, "target_market", "BR") or "BR").upper()
    opt_channel_ids = getattr(launch, "optimizer_channel_ids", None) or []
    if not isinstance(opt_channel_ids, list):
        opt_channel_ids = []
    return LaunchListItem(
        id=str(launch.id),
        name=launch.name or "Meu lançamento",
        niche_id=launch.niche_id,
        niche_name=niche_name,
        subniche_id=launch.subniche_id,
        subniche_name=subniche_name,
        content_plan_id=str(launch.content_plan_id) if launch.content_plan_id else None,
        target_market=tm,
        script_locale=getattr(launch, "script_locale", "pt-BR") or "pt-BR",
        suggested_global_seed_keywords=[],
        optimizer_channel_ids=opt_channel_ids,
        created_at=launch.created_at,
        is_active=(str(launch.id) == active_id),
        is_archived=bool(launch.is_archived),
        status=status,
        progress_percentage=min(100, pct),
    )


# --- Ideias de vídeo (geradas uma a uma por IA, como concorrente) ---
@router.post("/video-ideas", response_model=VideoIdeaGenerateResponse)
def generate_video_ideas(
    body: VideoIdeaGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera 1, 2, 3... ideias de vídeo por IA e persiste no banco (uma a uma).
    Depois o usuário seleciona as melhores para os 10 dias de geração de vídeos.
    """
    use_case = GenerateVideoIdeasUseCase(db)
    return use_case.execute(body, current_user.id)


@router.get("/video-ideas", response_model=List[VideoIdeaResponse])
def list_video_ideas(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    selected_only: bool = Query(False, description="Só ideias já atribuídas a um dia (9-18)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista ideias de vídeo do usuário (mais recentes primeiro)."""
    use_case = ListVideoIdeasUseCase(db)
    return use_case.execute(current_user.id, limit=limit, offset=offset, selected_only=selected_only)


@router.patch("/video-ideas/{idea_id}", response_model=VideoIdeaResponse)
def set_video_idea_selection(
    idea_id: str,
    body: VideoIdeaSelectionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atribui a ideia a um dia do roadmap (9-18) ou remove (selected_for_day=null)."""
    use_case = SetVideoIdeaSelectionUseCase(db)
    idea = use_case.execute(current_user.id, idea_id, body.selected_for_day)
    if not idea:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia não encontrada")
    return idea


@router.get("/niches/{niche_id}", response_model=NicheWithScore)
def get_niche_by_id(
    niche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna um nicho pelo ID com seu score mais recente."""
    use_case = GetNicheByIdUseCase(db)
    return use_case.execute(niche_id)


@router.get("/niches/{niche_id}/score", response_model=NicheScoreResponse)
def get_niche_score(
    niche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o score de oportunidade mais recente de um nicho."""
    use_case = GetNicheScoreUseCase(db)
    return use_case.execute(niche_id)


@router.get("/niches/{niche_id}/subniches", response_model=SubnichesResponse)
def get_niche_subniches(
    niche_id: int,
    limit: int = Query(200, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista subnichos de um nicho específico com seus scores (ordenados por nome).
    """
    use_case = GetNicheSubnichesUseCase(db)
    subniches_with_score = use_case.execute(niche_id)
    return SubnichesResponse(
        subniches=subniches_with_score[:limit],
        total=len(subniches_with_score)
    )


@router.get("/subniches/{subniche_id}/formats", response_model=VideoFormatsResponse)
def get_subniche_formats(
    subniche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista formatos de vídeo recomendados para um subnicho.
    """
    use_case = GetSubnicheFormatsUseCase(db)
    formats = use_case.execute(subniche_id)
    return VideoFormatsResponse(formats=formats, total=len(formats))


@router.get("/subniches/{subniche_id}/top-outliers", response_model=TopOutliersResponse)
def get_subniche_top_outliers(
    subniche_id: int,
    limit: int = Query(20, ge=1, le=50),
    days: int = Query(30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna vídeos outlier recentes como exemplos de sucesso.
    (Por enquanto lista outliers globais; filtro por subnicho virá com classificação de vídeos.)
    """
    use_case = GetSubnicheTopOutliersUseCase(db)
    return use_case.execute(subniche_id, limit=limit, days=days)


@router.get("/recommendations", response_model=RecommendationResponse)
def get_recommendations(
    goal: str = Query(..., pattern="^(income|personal|business)$"),
    country: Optional[str] = Query(None, min_length=2, max_length=2),
    time_available_hours: Optional[int] = Query(None, ge=1, le=168),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna nichos e subnichos recomendados baseado nos filtros.
    
    - **goal**: objetivo principal (income, personal, business)
    - **country**: código do país (ex: BR, US)
    - **time_available_hours**: horas disponíveis por semana
    - **limit**: número máximo de resultados
    """
    use_case = GetRecommendationsUseCase(db)
    niches, subniches = use_case.execute(
        goal=goal,
        country=country,
        time_available_hours=time_available_hours,
    )
    filters_applied = {
        "goal": goal,
        "country": country,
        "time_available_hours": time_available_hours
    }
    filters_applied = {k: v for k, v in filters_applied.items() if v is not None}
    
    return RecommendationResponse(
        niches=niches[:limit],
        subniches=subniches[:limit],
        total_results=len(niches) + len(subniches),
        filters_applied=filters_applied
    )


@router.post("/content-plan", response_model=ContentPlanGenerationResponse)
def generate_content_plan(
    request: ContentPlanGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera um plano de conteúdo personalizado baseado no nicho/subnicho e perfil do usuário.
    
    - **niche_id**: ID do nicho escolhido
    - **subniche_id**: ID do subnicho (opcional)
    - **period_days**: duração do plano (sempre 21 dias)
    - **goal**: objetivo principal (opcional)
    - **time_available_hours**: tempo disponível (opcional)
    """
    use_case = GenerateContentPlanUseCase(db)
    try:
        response = use_case.execute(request, current_user.id)
        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    # Remove generic exception handler to see detailed errors


@router.get("/content-plan/status", response_model=ContentPlanStatusResponse)
def get_content_plan_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Status para fluxo Caso A/B/C: usuário tem sessão (nicho)? tem plano?
    Frontend usa para decidir: mostrar "Ir para Starter AI" ou formulário Gerar ou plano ativo.
    """
    use_case = GetContentPlanStatusUseCase(db)
    status_data = use_case.execute(current_user.id)
    return ContentPlanStatusResponse(**status_data)


@router.get("/content-plan", response_model=ContentPlansResponse)
def get_user_content_plans(
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista os planos de conteúdo do usuário com paginação (limit/offset e total).
    """
    try:
        use_case = GetUserContentPlansUseCase(db)
        data = use_case.execute(current_user.id, limit=limit, offset=offset)
        return ContentPlansResponse(
            plans=data["plans"],
            total=data["total"],
            limit=data["limit"],
            offset=data["offset"],
        )
    except Exception as e:
        logger.exception("get_user_content_plans failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao listar planos: {str(e)}",
        )


def _valid_thumbnail_image_ids(db: Session, user_id, project_id: str):
    """IDs de imagem que ainda existem no thumbnail_history do projeto (galeria)."""
    rows = db.query(ThumbnailHistory.image_url).filter(
        ThumbnailHistory.user_id == user_id,
        ThumbnailHistory.project_id == project_id,
    ).all()
    ids = set()
    for (url,) in rows:
        if url and "generated-image/" in url:
            img_id = url.split("generated-image/")[-1].split("?")[0].strip("/")
            if img_id:
                ids.add(img_id)
    return ids


def _sanitize_plan_json_preview_urls(plan_json: Optional[str], valid_image_ids: set) -> Optional[str]:
    """
    Remove do plan_json as URLs de preview de thumbnail que não estão mais na galeria
    (thumbnail_history). Assim o front não tenta carregar thumb excluída.
    Se valid_image_ids estiver vazio, qualquer URL de generated-image é removida.
    """
    if not plan_json:
        return plan_json
    try:
        data = json.loads(plan_json)
    except (TypeError, json.JSONDecodeError):
        return plan_json
    days = data.get("days") or []
    for day in days:
        videos = day.get("videos") or []
        for video in videos:
            if not isinstance(video, dict):
                continue
            for key in ("generated_image_download_url", "generated_image_url"):
                url = video.get(key)
                if not url or "generated-image/" not in str(url):
                    continue
                img_id = str(url).split("generated-image/")[-1].split("?")[0].strip("/")
                if img_id and img_id not in valid_image_ids:
                    video["generated_image_download_url"] = None
                    video["generated_image_url"] = None
                    break
    return json.dumps(data, ensure_ascii=False)


@router.get("/content-plan/{plan_id}")
def get_content_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna detalhes de um plano de conteúdo específico.
    Inclui niche_name e subniche_name do banco (prioridade sobre plan_json desatualizado).
    Sanitiza plan_json: URLs de preview de thumb que não estão mais na galeria são removidas.
    """
    plan_uc = GetContentPlanByIdUseCase(db)
    plan = plan_uc.execute(plan_id, current_user.id)
    progress_uc = GetPlanProgressUseCase(db)
    progress_result = progress_uc.execute(current_user.id, plan_id)
    progress_list, completion_rate = progress_result if progress_result else ([], 0.0)
    valid_ids = _valid_thumbnail_image_ids(db, current_user.id, plan_id)
    plan_json_sanitized = _sanitize_plan_json_preview_urls(plan.plan_json, valid_ids)
    plan_dict = {
        "id": str(plan.id),
        "user_id": str(plan.user_id),
        "niche_id": plan.niche_id,
        "subniche_id": plan.subniche_id,
        "period_days": plan.period_days,
        "plan_json": plan_json_sanitized,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
    }
    if plan.niche_id:
        from app.repositories.niche_repository import NicheRepository, SubnicheRepository
        niche_repo = NicheRepository(db)
        subniche_repo = SubnicheRepository(db)
        n = niche_repo.get_by_id(plan.niche_id)
        s = subniche_repo.get_by_id(plan.subniche_id) if plan.subniche_id else None
        if n:
            plan_dict["niche_name"] = n.name
        if s:
            plan_dict["subniche_name"] = s.name
    return {
        "plan": plan_dict,
        "progress": progress_list,
        "completion_rate": completion_rate
    }


@router.patch("/content-plan/{plan_id}/progress", response_model=ProgressUpdateResponse)
def update_plan_progress(
    plan_id: str,
    request: ProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atualiza o progresso do usuário em um plano de conteúdo.
    
    - **step**: identificador do passo/marco
    - **status**: novo status (pending, completed, skipped)
    """
    plan_uc = GetContentPlanByIdUseCase(db)
    plan = plan_uc.execute(plan_id, current_user.id)
    try:
        update_uc = UpdateUserProgressUseCase(db)
        completion_rate = update_uc.execute(
            current_user.id, plan_id, request.step, request.status
        )
        progress_uc = GetPlanProgressUseCase(db)
        progress_result = progress_uc.execute(current_user.id, plan_id)
        progress_list = progress_result[0] if progress_result else []
        next_step = None
        for progress in progress_list:
            if progress.status == "pending":
                next_step = progress.step
                break
        
        # Obter o progresso atualizado
        updated_progress = None
        for progress in progress_list:
            if progress.step == request.step:
                updated_progress = progress
                break
        
        # Se updated_progress for None, criar um novo progresso
        if updated_progress is None:
            from app.models.niche import UserProgress
            import uuid
            plan_id_uuid = uuid.UUID(plan_id) if isinstance(plan_id, str) else plan_id
            updated_progress = UserProgress(
                user_id=current_user.id,
                plan_id=plan_id_uuid,
                step=request.step,
                status=request.status
            )
            db.add(updated_progress)
            db.commit()
        
        return ProgressUpdateResponse(
            progress=updated_progress,
            completion_rate=completion_rate,
            next_step=next_step
        )
        
    except Exception as e:
        logger.exception(f"Error updating plan progress: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update progress: {str(e)}"
        )


@router.get("/content-plan/{plan_id}/progress")
def get_plan_progress(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o progresso detalhado de um plano de conteúdo.
    """
    use_case = GetPlanProgressUseCase(db)
    progress_list, completion_rate = use_case.execute(current_user.id, plan_id)
    return {
        "progress": progress_list,
        "completion_rate": completion_rate,
        "total_steps": len(progress_list),
        "completed_steps": len([p for p in progress_list if p.status == "completed"]),
        "pending_steps": len([p for p in progress_list if p.status == "pending"]),
        "skipped_steps": len([p for p in progress_list if p.status == "skipped"])
    }


@router.post("/content-plan/{plan_id}/days/{day_number}/variation")
def generate_day_variation(
    plan_id: str,
    day_number: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera uma nova versão (título, hook, script, CTA) para o dia do plano.
    Retorno: newTitle, newHook, newScript (array), newCta. Front pode copiar ou exibir.
    """
    if day_number < 1 or day_number > 30:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be 1-30")
    use_case = GenerateDayVariationUseCase(db)
    return use_case.execute(current_user.id, plan_id, day_number)


@router.post("/kit-drafts", response_model=KitDraftResponse)
def create_kit_draft(
    body: KitDraftCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Cria um draft de kit no banco (ContentPlan com um dia/vídeo).
    Usado pelo Gerador de Conteúdo ao clicar em "Abrir Central do Kit".
    Retorna draft_id para navegar: /dashboard/kit-viral?draft_id=xxx
    """
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository, ContentPlanRepository
    from app.models.niche import ContentPlan

    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    plan_repo = ContentPlanRepository(db)

    niche_name = (body.niche or "").strip() or "Technology"
    subniche_name = (body.subniche or "").strip() or niche_name
    niche = niche_repo.get_by_name(niche_name)
    if not niche:
        all_niches = niche_repo.get_all()
        niche = all_niches[0] if all_niches else None
    if not niche:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nenhum nicho encontrado no banco")
    subniche = subniche_repo.get_by_name_and_niche(subniche_name, niche.id) if niche else None
    if not subniche:
        subniches = subniche_repo.get_by_niche_id(niche.id)
        subniche = subniches[0] if subniches else None
    subniche_id = subniche.id if subniche else None

    script_text = body.formatted_script or body.script
    narration = body.narration_ready_text or script_text
    video_data = {
        "script": script_text,
        "title": (body.topic or "").strip() or (script_text[:80] + "..." if len(script_text) > 80 else script_text),
        "niche": niche.name,
        "subniche": subniche.name if subniche else niche.name,
        "formatted_script": script_text,
        "narration_ready_text": narration,
    }
    plan_data = {
        "niche": niche.name,
        "subniche": subniche.name if subniche else niche.name,
        "days": [{"day": 9, "videos": [video_data]}],
    }
    plan = ContentPlan(
        user_id=current_user.id,
        niche_id=niche.id,
        subniche_id=subniche_id,
        period_days=21,
        plan_json=json.dumps(plan_data, ensure_ascii=False),
    )
    created = plan_repo.create(plan)
    return KitDraftResponse(draft_id=str(created.id))


class KitViralDeleteSceneAssetsBody(BaseModel):
    """IDs de ficheiros gerados (nomes no storage), não paths completos."""

    image_ids: List[str] = Field(default_factory=list)
    video_ids: List[str] = Field(default_factory=list)


@router.post("/kit-viral/delete-scene-assets")
def kit_viral_delete_scene_assets(
    body: KitViralDeleteSceneAssetsBody,
    current_user: User = Depends(get_current_user),
):
    """
    Apaga imagens e vídeos de cena do R2/filesystem (Kit Viral). Só aceita IDs que pertençam ao utilizador.
    """
    from app.services.generated_image_storage import delete_generated_image
    from app.services.generated_video_storage import delete_generated_video

    uid = current_user.id
    seen_i: set[str] = set()
    seen_v: set[str] = set()
    di = 0
    dv = 0
    for raw in body.image_ids:
        s = (raw or "").strip()
        if not s or s in seen_i:
            continue
        seen_i.add(s)
        if delete_generated_image(s, uid):
            di += 1
    for raw in body.video_ids:
        s = (raw or "").strip()
        if not s or s in seen_v:
            continue
        seen_v.add(s)
        if delete_generated_video(s, uid):
            dv += 1
    return {"deleted_images": di, "deleted_videos": dv}


@router.patch("/content-plan/{plan_id}/days/{day_number}")
def update_plan_day(
    plan_id: str,
    day_number: int,
    body: PlanDayUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atualiza ideias e/ou vídeos de um dia (9-18) do plano. Meu Lançamento: 3 ideias e 3 roteiros por dia.
    """
    if day_number < 9 or day_number > 18:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be 9-18")
    use_case = UpdatePlanDayContentUseCase(db)
    try:
        day_entry = use_case.execute(
            plan_id=plan_id,
            user_id=current_user.id,
            day_number=day_number,
            ideas=body.ideas,
            videos=body.videos,
        )
        return {"day": day_number, "ideas": day_entry.get("ideas", []), "videos": day_entry.get("videos", [])}
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/content-plan/{plan_id}/days/{day_number}/generate-ideas")
def generate_plan_day_ideas(
    plan_id: str,
    day_number: int,
    modeling: GenerateDayIdeasModeling | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera 3 ideias de vídeo para o dia (9-18) via IA e persiste no plano. Meu Lançamento.
    Aceita contexto opcional de modelagem (vídeo Outlier de referência). Não usa limite de palavras.
    """
    if day_number < 9 or day_number > 18:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be 9-18")
    plan_uc = GetContentPlanByIdUseCase(db)
    plan = plan_uc.execute(plan_id, current_user.id)
    plan_data = json.loads(plan.plan_json) if plan.plan_json else {}
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    niche_obj = niche_repo.get_by_id(plan.niche_id) if plan.niche_id else None
    subniche_obj = subniche_repo.get_by_id(plan.subniche_id) if plan.subniche_id else None
    niche = (niche_obj.name if niche_obj else None) or plan_data.get("niche") or "Nicho"
    subniche = (subniche_obj.name if subniche_obj else None) or plan_data.get("subniche") or niche
    days = plan_data.get("days", [])
    existing_titles = []
    for i, d in enumerate(days):
        if i != day_number - 9:
            for idea in (d.get("ideas") or []):
                t = (idea.get("title") or "").strip()
                if t:
                    existing_titles.append(t)
    # Idioma do roteiro: UserLaunch.script_locale (pt-BR, en-US, pt-PT, es-ES, …)
    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_content_plan_id(str(current_user.id), plan_id)
    script_locale = getattr(launch, "script_locale", None) or "pt-BR"
    llm_language = resolve_and_check_script_locale(db, script_locale, default="pt-BR")
    from app.api.llm import generate_video_ideas_impl
    result = generate_video_ideas_impl(
        db=db,
        user_id=str(current_user.id),
        niche=niche,
        subniche=subniche,
        count=3,
        content_type="video",
        language=llm_language,
        day_number=day_number,
        existing_titles=existing_titles if existing_titles else None,
        reference_video_title=modeling.reference_video_title if modeling else None,
    )
    ideas = result["ideas"]
    modeling_meta = None
    if modeling and modeling.reference_video_title:
        modeling_meta = {
            "reference_video_title": modeling.reference_video_title,
            "hook_style": modeling.hook_style,
        }
    update_uc = UpdatePlanDayContentUseCase(db)
    update_uc.execute(
        plan_id=plan_id,
        user_id=current_user.id,
        day_number=day_number,
        ideas=ideas,
        modeling_metadata=modeling_meta,
    )
    metadata = result.get("metadata", {})
    if modeling and modeling.reference_video_title:
        metadata["reference_video_title"] = modeling.reference_video_title
        metadata["modeled"] = True
    return {"ideas": ideas, "metadata": metadata}


@router.post("/content-plan/{plan_id}/days/{day_number}/generate-scripts")
def generate_plan_day_scripts(
    plan_id: str,
    day_number: int,
    modeling: GenerateDayModelingContext | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera 3 roteiros (título, hook, script) para o dia (9-18) a partir das 3 ideias do dia via IA. Meu Lançamento.
    Quando modeling é fornecido, repassa título/gancho de referência ao pipeline Expert (sem transcrição/espelho).
    """
    if day_number < 9 or day_number > 18:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be 9-18")
    plan_uc = GetContentPlanByIdUseCase(db)
    plan = plan_uc.execute(plan_id, current_user.id)
    plan_data = json.loads(plan.plan_json) if plan.plan_json else {}
    days = plan_data.get("days", [])
    # Meu Lançamento: days[0]=dia9, days[1]=dia10, ... (índice = day_number - 9)
    day_index = day_number - 9
    if day_index < 0 or day_index >= len(days):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Day not found in plan")
    day_entry = days[day_index]
    ideas = day_entry.get("ideas") or []
    if len(ideas) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gere as 3 ideias do dia antes de gerar os roteiros.",
        )
    # Priorizar niche/subniche do banco (plan.niche_id/subniche_id) sobre plan_json (pode estar desatualizado)
    from app.repositories.niche_repository import NicheRepository, SubnicheRepository
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    niche_obj = niche_repo.get_by_id(plan.niche_id) if plan.niche_id else None
    subniche_obj = subniche_repo.get_by_id(plan.subniche_id) if plan.subniche_id else None
    niche = (niche_obj.name if niche_obj else None) or plan_data.get("niche") or "Nicho"
    subniche = (subniche_obj.name if subniche_obj else None) or plan_data.get("subniche") or niche
    launch_repo = UserLaunchRepository(db)
    launch = launch_repo.get_by_content_plan_id(str(current_user.id), plan_id)
    script_locale = getattr(launch, "script_locale", None) or "pt-BR"
    llm_language = resolve_and_check_script_locale(db, script_locale, default="pt-BR")
    from app.api.llm import (
        generate_script_impl,
        normalize_typo_marked_script_markers,
        _parse_hook_and_script,
        ensure_modeled_script_markers,
        _extract_gancho_from_marked_script,
        enforce_max_words_preserving_script_markers,
    )
    from app.models.user import subscription_allows_platform_script_runpod
    from app.services.video_runpod_integration_service import (
        platform_script_runpod_api_key_configured,
        resolve_platform_script_runpod_llm_config,
    )

    ref_title = modeling.reference_video_title if modeling else None
    ref_id = modeling.reference_video_id if modeling else None
    hook_style_m = modeling.hook_style if modeling else None
    max_words_m = modeling.max_words if modeling else None

    requested_video_index = modeling.video_index if modeling else None
    use_platform_rp = bool(modeling and modeling.use_platform_runpod)
    preferred_llm = (modeling.llm_config_id if modeling else None) if not use_platform_rp else None
    if use_platform_rp:
        if not subscription_allows_platform_script_runpod(current_user.subscription_plan):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RunPod da plataforma está disponível apenas nos planos Pro e Enterprise.",
            )
        if not platform_script_runpod_api_key_configured(db) or not resolve_platform_script_runpod_llm_config(
            db
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RunPod da plataforma não está configurado no Admin.",
            )

    requested_max_words = modeling.max_words if modeling and modeling.max_words else None
    if requested_max_words is not None:
        # Alinhado ao Meu Lançamento: mínimo 300 palavras no slider.
        requested_max_words = max(300, min(2000, int(requested_max_words)))

    def _enforce_max_words(text: str, max_words: int | None) -> str:
        return enforce_max_words_preserving_script_markers(text, max_words)
    if requested_video_index is not None and requested_video_index not in (1, 2, 3):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="video_index must be 1, 2 or 3",
        )

    target_indices = [requested_video_index - 1] if requested_video_index is not None else [0, 1, 2]

    existing_videos = list(day_entry.get("videos") or [])
    while len(existing_videos) < 3:
        existing_videos.append({})

    # PicoClaw: se há vídeo de referência (id), exigimos beats estruturados com tempo exato.
    retention_payload: dict | None = None
    if ref_id:
        from app.services.picoclaw_retention_service import (
            fetch_retention_beats_via_picoclaw,
            resolve_retention_byok,
        )

        byok_trip = resolve_retention_byok(
            db,
            str(current_user.id),
            preferred_llm_config_id=preferred_llm,
        )
        if not byok_trip:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error": "picoclaw_retention_required",
                    "reason": "picoclaw_byok_required",
                    "message": (
                        "Configure pelo menos uma chave BYOK (OpenAI, Google Gemini, Groq ou Anthropic) "
                        "em Configurações — o PicoClaw usa a mesma fila que o roteiro para chamar o LLM no vídeo de referência. "
                        "RunPod da plataforma não substitui este passo."
                    ),
                },
            )
        _bp, _bkey, _bmodel = byok_trip
        r = fetch_retention_beats_via_picoclaw(
            ref_id.strip(),
            locale_hint=llm_language,
            byok_provider=_bp,
            byok_api_key=_bkey,
            byok_model=_bmodel,
        )
        if not r.ok:
            logger.warning(
                "PicoClaw retention failed: reason=%s | message=%s",
                r.reason,
                (r.message or "")[:2500],
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error": "picoclaw_retention_required",
                    "reason": r.reason,
                    "message": r.message
                    or "PicoClaw não retornou JSON de beats de retenção com tempos exatos; não é possível gerar roteiro modelado.",
                },
            )
        retention_payload = r.payload if isinstance(r.payload, dict) else None

    for i in target_indices:
        idea = ideas[i]
        idea_title = idea.get("title") or idea.get("title_idea") or f"Ideia {i + 1}"
        idea_desc = idea.get("description") or ""
        prev_slot: dict = {}
        if i < len(existing_videos) and isinstance(existing_videos[i], dict):
            prev_slot = dict(existing_videos[i])

        script_result = generate_script_impl(
            db=db,
            user_id=str(current_user.id),
            niche=niche,
            subniche=subniche,
            topic=idea_title,
            idea_description=idea_desc,
            duration_minutes=8,
            style="educational",
            language=llm_language,
            reference_video_title=ref_title,
            reference_retention_beats=retention_payload,
            hook_style=hook_style_m,
            max_words=max_words_m,
            subscription_plan=str(current_user.subscription_plan or ""),
            llm_config_id=preferred_llm,
            use_platform_runpod=use_platform_rp,
        )
        raw = _enforce_max_words(script_result.get("script") or "", requested_max_words)
        raw = normalize_typo_marked_script_markers(raw)
        if not (raw or "").strip() and (idea_desc or "").strip():
            raw = (idea_desc or "").strip()
        hook, script = _parse_hook_and_script(raw)
        if "[GANCHO]" not in (script or "").upper():
            script = ensure_modeled_script_markers(script, hook)
            hook = _extract_gancho_from_marked_script(script) or hook
        sm = script_result.get("metadata") or {}
        video_entry = {
            **prev_slot,
            "title": idea_title,
            "hook": hook,
            "script": script,
            "llm": {
                "byok_provider": sm.get("byok_provider"),
                "byok_model": sm.get("byok_model"),
                "byok_config_id": sm.get("byok_config_id"),
                "script_pipeline": sm.get("script_pipeline", "single_call"),
                "script_completion_retries": sm.get("script_completion_retries", 0),
            },
        }
        video_entry.pop("mirror_warnings", None)
        if modeling and (ref_id or ref_title):
            if ref_title:
                video_entry["reference_video_title"] = ref_title
            if ref_id:
                video_entry["reference_video_id"] = ref_id
            video_entry["hook_style"] = hook_style_m
            video_entry["modeled"] = True
        if not (video_entry.get("script") or "").strip():
            old_s = prev_slot.get("script")
            if old_s:
                if isinstance(old_s, list):
                    video_entry["script"] = "\n".join(str(x) for x in old_s)
                else:
                    video_entry["script"] = str(old_s)
                if prev_slot.get("hook"):
                    video_entry["hook"] = str(prev_slot["hook"])
                errs = list(video_entry.get("generation_warnings") or [])
                errs.append(
                    "Geração não retornou texto; mantido o roteiro anterior salvo no plano."
                )
                video_entry["generation_warnings"] = errs[:8]
        # Texto único para plan_json + Kit Viral (evita script vazio com formatted_script antigo)
        sraw = video_entry.get("script")
        if isinstance(sraw, list):
            sraw = "\n".join(str(x) for x in sraw)
            video_entry["script"] = sraw
        st = (str(sraw) if sraw is not None else "").strip()
        if st:
            video_entry["script"] = st
            video_entry["formatted_script"] = st
        else:
            video_entry["script"] = ""
            video_entry.pop("formatted_script", None)

        existing_videos[i] = video_entry
    update_uc = UpdatePlanDayContentUseCase(db)
    update_uc.execute(plan_id=plan_id, user_id=current_user.id, day_number=day_number, videos=existing_videos)
    return {"videos": existing_videos}


@router.delete("/content-plan/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_content_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exclui um plano de conteúdo. Só o dono pode excluir.
    """
    use_case = DeleteContentPlanUseCase(db)
    use_case.execute(plan_id, current_user.id)
    return None


@router.post("/classify/batch")
def batch_classify_videos(
    video_ids: List[str] = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Classifica múltiplos vídeos em batch.
    
    Retorna um dicionário com video_id -> (niche_id, subniche_id).
    """
    if len(video_ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 100 videos per batch"
        )
    use_case = BatchClassifyVideosUseCase(db)
    results = use_case.execute(video_ids)
    return {
        "results": results,
        "total_videos": len(video_ids),
        "classified_count": len([r for r in results.values() if r[0] is not None]),
        "processed_at": datetime.utcnow().isoformat()
    }


@router.post("/classify/{video_id}")
def classify_video(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Classifica um vídeo em niche e subnicho.
    
    Retorna os IDs do niche e subnicho classificados.
    """
    try:
        use_case = ClassifyVideoUseCase(db)
        niche_id, subniche_id = use_case.execute(video_id)
        return {
            "video_id": video_id,
            "niche_id": niche_id,
            "subniche_id": subniche_id,
            "classified_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.exception(f"Error classifying video {video_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao classificar vídeo: {str(e)}"
        )


@router.get("/classifier/stats")
def get_classifier_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas do classificador de nichos.
    """
    use_case = GetClassifierStatsUseCase(db)
    stats = use_case.execute()
    return {
        "stats": stats,
        "retrieved_at": datetime.utcnow().isoformat()
    }


@router.get("/cache/stats")
def get_cache_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas do cache de recomendações.
    """
    use_case = GetCacheStatsUseCase(db)
    stats = use_case.execute()
    return {
        "cache_stats": stats,
        "retrieved_at": datetime.utcnow().isoformat()
    }


@router.post("/cache/clear")
def clear_cache(
    pattern: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Limpa o cache de recomendações.
    
    Args:
        pattern: Padrão específico para limpar (opcional). Se None, limpa tudo.
    """
    use_case = ClearRecommendationCacheUseCase(db)
    cleared_count, message = use_case.execute(pattern)
    return {
        "message": message,
        "cleared_keys": cleared_count,
        "cleared_at": datetime.utcnow().isoformat()
    }


@router.post("/generate-script")
def generate_video_script(
    niche: str = Query(..., description="Video niche"),
    subniche: str = Query(..., description="Video subniche"),
    duration_minutes: int = Query(default=10, description="Target duration in minutes"),
    style: str = Query(default="educational", description="Video style"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera script para vídeo usando LLM configurada do usuário.
    """
    try:
        use_case = GenerateVideoScriptUseCase(db)
        result = use_case.execute(
            user_id=str(current_user.id),
            niche=niche,
            subniche=subniche,
            duration_minutes=duration_minutes,
            style=style,
            provider=provider,
            model=model,
        )
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating script: {str(e)}"
        )


@router.post("/generate-titles")
def generate_video_titles(
    topic: str = Query(..., description="Video topic"),
    niche: str = Query(..., description="Video niche"),
    count: int = Query(default=5, ge=1, le=20, description="Number of titles to generate"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera títulos para vídeo usando LLM configurada do usuário.
    """
    try:
        use_case = GenerateVideoTitlesUseCase(db)
        result = use_case.execute(
            user_id=str(current_user.id),
            topic=topic,
            niche=niche,
            count=count,
            provider=provider,
            model=model,
        )
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating titles: {str(e)}"
        )


@router.post("/generate-ideas")
def generate_content_ideas(
    niche: str = Query(..., description="Content niche"),
    subniche: str = Query(..., description="Content subniche"),
    count: int = Query(default=10, ge=1, le=30, description="Number of ideas to generate"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera ideias de conteúdo usando LLM configurada do usuário.
    """
    try:
        use_case = GenerateContentIdeasUseCase(db)
        result = use_case.execute(
            user_id=str(current_user.id),
            niche=niche,
            subniche=subniche,
            count=count,
            provider=provider,
            model=model,
        )
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating ideas: {str(e)}"
        )


@router.get("/llm-configs")
def get_llm_configs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna configurações LLM do usuário.
    """
    try:
        use_case = GetUserLlmConfigsUseCase(db)
        configs = use_case.execute(str(current_user.id))
        return {
            "configs": configs,
            "total": len(configs),
            "retrieved_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM configs: {str(e)}"
        )


@router.get("/llm-usage")
def get_llm_usage_stats(
    days: int = Query(default=30, ge=1, le=365, description="Period in days"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas de uso das LLMs do usuário.
    """
    try:
        use_case = GetLlmUsageStatsUseCase(db)
        stats = use_case.execute(str(current_user.id), days)
        return {
            "stats": stats,
            "retrieved_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM usage stats: {str(e)}"
        )
