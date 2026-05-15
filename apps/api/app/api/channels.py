import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from typing import Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.channel import (
    ChannelCreate,
    ChannelResponse,
    ChannelUpdate,
    ChannelsListResponse,
    ChannelModelRequest,
    ChannelModelResponse,
    ChannelStrategyRequest,
    ChannelStrategyResponse,
    ChannelVideoEnrichRequest,
    ChannelVideoEnrichResponse,
    ChannelVideoCommentsResponse,
    VideoCommentSampleItem,
    VideoScriptStructureOut,
)
from app.schemas.ranking import ChannelGradeResponse, RankingListResponse, ChannelComparisonResponse
from app.pro.application.use_cases import (
    AddChannelUseCase,
    ListMyChannelsUseCase,
    UpdateChannelUseCase,
    RefreshChannelUseCase,
    RemoveChannelUseCase,
    ListDeletedChannelsUseCase,
    GetChannelGrowthHistoryUseCase,
    GetGrowthRankingsUseCase,
    GetChannelAnalysisUseCase,
    GetChannelRankingUseCase,
    GetChannelGradeUseCase,
    GetSimilarChannelsUseCase,
    CompareChannelsUseCase,
    RunUpdateAllSnapshotsUseCase,
    RunRefreshDiscoveryCacheUseCase,
    RunSeedDiscoveryPopularQueriesUseCase,
    RunWarmDiscoveryCacheRegionsUseCase,
)
from app.core.database import get_db
from app.core.config import settings
from app.shared.exceptions import DomainException
from app.utils.youtube_api import get_user_youtube_api_key
from app.services.channel_model_service import (
    resolve_channel_input,
    get_channel_top_videos,
    get_channel_info,
    aggregate_topics,
    compute_trend,
    build_channel_titles_prompt,
    parse_suggested_titles,
    build_strategy_titles_prompt,
    parse_suggested_strategy_titles,
    fetch_top_video_comments,
)
from app.services.youtube_transcript_service import fetch_youtube_transcript_segments
from app.services.transcript_structure_analysis import analyze_transcript_structure
from app.core.use_cases.extract_seo_use_case import ExtractSeoUseCase
from app.services.seo_expert_service import SeoExpertService
from app.services.llm_ai_service import LLMService
from app.api.llm import get_llm_service

router = APIRouter(prefix="/api/channels", tags=["channels"])


@router.post("", response_model=ChannelResponse, status_code=status.HTTP_201_CREATED)
def add_channel(
    data: ChannelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Adiciona um canal do YouTube para rastreamento (por ID). Usa API key do usuário (Configuração de Dados Híbridos) se configurada."""
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    use_case = AddChannelUseCase(db)
    return use_case.execute(current_user.id, data, youtube_api_key=youtube_api_key)


@router.get("", response_model=ChannelsListResponse)
def list_my_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Máximo de canais por página"),
    offset: int = Query(0, ge=0, description="Deslocamento para paginação"),
):
    """Lista os canais que o usuário está rastreando (com crescimento 7d e estimativa de ganhos). Suporta paginação via limit/offset."""
    use_case = ListMyChannelsUseCase(db)
    return use_case.execute(current_user.id, limit=limit, offset=offset)


@router.patch("/{channel_id}", response_model=ChannelResponse)
def update_channel(
    channel_id: str,
    data: ChannelUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (ex: categoria/nicho)."""
    use_case = UpdateChannelUseCase(db)
    return use_case.execute(channel_id, current_user.id, data)


@router.patch("/{channel_id}/refresh", response_model=ChannelResponse)
def refresh_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza metadados do canal (título, thumbnail, inscritos) pela YouTube API e snapshot do dia. Usa API key do usuário (Configuração de Dados Híbridos) se configurada."""
    youtube_api_key = get_user_youtube_api_key(db, current_user)
    use_case = RefreshChannelUseCase(db)
    return use_case.execute(channel_id, current_user.id, youtube_api_key=youtube_api_key)


@router.post("/jobs/update-snapshots", status_code=status.HTTP_200_OK)
def update_all_snapshots_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Endpoint para job agendado atualizar snapshots de todos os canais.
    Protegido por token (configure JOBS_TOKEN no .env).
    Pode ser chamado via cron: curl -H "X-Jobs-Token: <token>" http://api:8000/api/channels/jobs/update-snapshots
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    use_case = RunUpdateAllSnapshotsUseCase(db)
    return use_case.execute()


@router.post("/jobs/refresh-discovery-cache", status_code=status.HTTP_200_OK)
def refresh_discovery_cache_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Purga linhas antigas, atualiza view_count via ``videos.list`` (lotes de 50),
    recalcula outlier_score e baseline/Z-score por canal. Requer ``YOUTUBE_API_KEY``.
    Protegido por ``JOBS_TOKEN`` (igual aos outros jobs).
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    use_case = RunRefreshDiscoveryCacheUseCase(db)
    return use_case.execute()


@router.post("/jobs/warm-discovery-cache", status_code=status.HTTP_200_OK)
def warm_discovery_cache_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Ingestão agressiva do ``youtube_video_discovery_cache``.

    - **Fase recente:** uma varredura ``recent_scan`` por cada ISO (CSV em
      ``DISCOVERY_CACHE_WARM_REGIONS``; vazio = ~90 mercados internos).
    - **Fase nicho (ligada por defeito):** 15 ISOs prioritários × até 10 termos
      (default **150** buscas). Desligar: ``DISCOVERY_CACHE_WARM_ENABLE_NICHE_PASS=false``.
      Queries: ``DISCOVERY_CACHE_WARM_NICHE_QUERIES`` (separador ``;``) ou lista interna.

    **Filtro de views:** ``DISCOVERY_CACHE_WARM_MIN_VIEWS`` (default **5000**; ``0`` = sem corte).

    Equivalente técnico a muitas buscas live — correr já com ``POST`` (não esperar só o cron).
    Ver também ``/jobs/seed-discovery-popular-queries`` (métricas de uso na migração ``059_discovery_pop``).

    Protegido por ``JOBS_TOKEN``.
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    use_case = RunWarmDiscoveryCacheRegionsUseCase(db)
    return use_case.execute()


@router.post("/jobs/seed-discovery-popular-queries", status_code=status.HTTP_200_OK)
def seed_discovery_popular_queries_job(
    x_jobs_token: str = Header(..., alias="X-Jobs-Token"),
    db: Session = Depends(get_db),
):
    """
    Ingestão usando as queries mais repetidas em ``GET /api/dashboard/search-videos-live``
    (tabela ``discovery_query_popularity``, migração ``059_discovery_pop``),
    mais ``DISCOVERY_CACHE_SEED_QUERIES_EXTRA`` (termos extra separados por ``|``).
    Por cada par ``(termo × região ISO prioritária)`` usa a mesma pipeline que a busca manual.
    ``DISCOVERY_CACHE_SEED_REGIONS`` (CSV) sobrescreve as 15 regiões internas; vazio = default.

    Protegido por ``JOBS_TOKEN``. Desligar agendamento: ``DISCOVERY_CACHE_SEED_JOB_ENABLED=false``.
    """
    if not settings.jobs_token or settings.jobs_token != x_jobs_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
        )
    use_case = RunSeedDiscoveryPopularQueriesUseCase(db)
    return use_case.execute()


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um canal do seu rastreamento."""
    use_case = RemoveChannelUseCase(db)
    use_case.execute(channel_id, current_user.id)


@router.get("/deleted/list", response_model=list[ChannelResponse])
def list_deleted_channels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista canais excluídos/deletados que o usuário rastreava.
    Útil para identificar canais que sumiram do YouTube.
    """
    use_case = ListDeletedChannelsUseCase(db)
    return use_case.execute(current_user.id)


@router.get("/{channel_id}/growth-history", response_model=list[dict])
def get_channel_growth_history(
    channel_id: str,
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Histórico de crescimento do canal (views e subs) nos últimos N dias.
    Default: 30 dias. Min: 7, Max: 365.
    """
    use_case = GetChannelGrowthHistoryUseCase(db)
    return use_case.execute(channel_id, current_user.id, days)


@router.get("/rankings/growth", response_model=list[dict])
def get_growth_rankings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=5, le=50),
):
    """
    Rankings de canais com maior crescimento (views e subs ganhos em 7d).
    Retorna top N canais com maior crescimento.
    """
    use_case = GetGrowthRankingsUseCase(db)
    return use_case.execute(current_user.id, limit)


@router.get("/{channel_id}/analyze", response_model=dict)
def analyze_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Análise detalhada de um canal.
    Retorna métricas básicas do canal + analytics (se disponível).
    """
    use_case = GetChannelAnalysisUseCase(db)
    return use_case.execute(channel_id, current_user)


# ----- Motor D: Channel Modeler (apenas Creator/Pro) -----

CHANNEL_MODEL_PLANS = ("creator", "pro", "enterprise")


def _require_channel_model_plan(current_user: User) -> None:
    plan = (current_user.subscription_plan or "starter").lower()
    if plan not in CHANNEL_MODEL_PLANS:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "code": "CHANNEL_MODEL_PLAN_REQUIRED",
                "message": "Modelagem de canal está disponível nos planos Creator e Pro. Faça upgrade para desbloquear.",
                "upgrade_to": "creator",
            },
        )


@router.post("/model", response_model=ChannelModelResponse)
async def model_channel(
    body: ChannelModelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Motor D: Modelagem profunda de canal. Aceita URL ou ID do canal e retorna
    Raio-X: top vídeos, pilares de conteúdo, tendência e 5 ideias de títulos via IA.
    Disponível apenas para planos Creator e Pro. Starter retorna 402.
    """
    _require_channel_model_plan(current_user)

    api_key = get_user_youtube_api_key(db, current_user)
    if not api_key or len(api_key.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure a API do YouTube em Configurações > Configuração de Dados Híbridos para usar a Modelagem de Canal.",
        )

    try:
        channel_id = resolve_channel_input(body.channel_url_or_id, api_key)
    except (ValueError, HTTPException) as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    try:
        channel_info = await get_channel_info(channel_id, api_key)
        videos = await get_channel_top_videos(channel_id, api_key, max_results=50, published_after_days=180)
    except HTTPException:
        raise
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Falha temporária de rede ao contactar a YouTube API. Tente novamente em instantes.",
        ) from e
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        ) from e

    if not videos:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhum vídeo encontrado nos últimos 6 meses para este canal.",
        )

    pillars = aggregate_topics(videos, top_n=3)
    trend = compute_trend(videos, last_n=5)

    # Top 10 títulos para a IA
    top_titles = [v.get("title") or "" for v in videos[:10]]
    suggested_titles: list[str] = []
    try:
        llm = get_llm_service(db)
        prompt = build_channel_titles_prompt(top_titles, channel_info.get("title") or "Canal")
        result = llm.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="channel_model_titles",
            max_tokens=500,
            temperature=0.7,
        )
        content = (result or {}).get("content") or ""
        suggested_titles = parse_suggested_titles(content)
    except Exception:
        suggested_titles = []

    return ChannelModelResponse(
        channel_id=channel_id,
        channel_title=channel_info.get("title") or "",
        channel_thumbnail_url=channel_info.get("thumbnail_url") or "",
        channel_description=channel_info.get("description") or "",
        channel_topic_categories=channel_info.get("topic_categories") or [],
        total_videos_analyzed=len(videos),
        top_videos=videos,
        pillars=pillars,
        trend=trend,
        suggested_titles=suggested_titles,
        channel_subscriber_count=channel_info.get("subscriber_count"),
        channel_video_count=channel_info.get("video_count"),
        channel_view_count=channel_info.get("view_count"),
    )


@router.post("/model/strategy", response_model=ChannelStrategyResponse)
def model_channel_strategy(
    body: ChannelStrategyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera 3 títulos que misturam os pilares (top assuntos) do canal.
    Disponível apenas para planos Creator e Pro.
    """
    _require_channel_model_plan(current_user)

    try:
        llm = get_llm_service(db)
        prompt = build_strategy_titles_prompt(body.pillar_labels, body.channel_title or "")
        result = llm.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="channel_model_strategy",
            max_tokens=400,
            temperature=0.7,
        )
        raw = result or {}
        content = raw.get("content") or raw.get("text") or ""
        if not isinstance(content, str):
            content = ""
        suggested = parse_suggested_strategy_titles(content)
        if not suggested and content:
            logger.warning(
                "channel_model_strategy: LLM returned content but parser got no titles. "
                "content_len=%s preview=%s",
                len(content),
                content[:200],
            )
            # Último fallback: pegar as 3 primeiras linhas não vazias como títulos
            lines = [ln.strip() for ln in content.strip().splitlines() if ln.strip()]
            for ln in lines[:3]:
                cleaned = ln.lstrip("0123456789.-)* ")
                if len(cleaned) > 2:
                    suggested.append(cleaned)
    except ValueError as e:
        msg = str(e)
        if "LLM" in msg or "config" in msg.lower() or "configuration" in msg.lower():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "code": "LLM_NOT_CONFIGURED",
                    "message": "Configure uma LLM em Configurações (API key) para usar esta função.",
                },
            ) from e
        logger.warning("channel_model_strategy failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"message": msg or "Erro ao gerar estratégia. Tente novamente."},
        ) from e
    except Exception as e:
        logger.warning("channel_model_strategy failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Erro ao gerar estratégia. Verifique se há uma LLM configurada em Configurações.",
            },
        ) from e

    return ChannelStrategyResponse(suggested_strategy_titles=suggested)


@router.post("/model/enrich-video", response_model=ChannelVideoEnrichResponse)
async def enrich_channel_model_video(
    body: ChannelVideoEnrichRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Camada técnica: legendas públicas → ritmo de edição (heurística) + SEO Extractor Plus (LLM).
    Complementa o Raio-X visual sem substituir o pipeline mirror em /api/script-modeling/mirror.
    """
    _require_channel_model_plan(current_user)

    segments = fetch_youtube_transcript_segments(body.video_id.strip())
    if not segments:
        return ChannelVideoEnrichResponse(
            video_id=body.video_id.strip(),
            transcript_available=False,
            transcript_error=(
                "Legendas indisponíveis para este vídeo (idioma, desativadas, vídeo sem falas ou bloqueio temporário)."
            ),
            structure=None,
            seo=None,
            seo_error=None,
        )

    raw_structure = analyze_transcript_structure(segments)
    structure = VideoScriptStructureOut(**raw_structure)

    seo_resp = None
    seo_err: str | None = None
    if body.run_seo:
        joined = " ".join(str(s.get("text") or "").strip() for s in segments)
        try:
            ai_service = LLMService(user_id=str(current_user.id))
            seo_service = SeoExpertService(ai_service=ai_service)
            use_case = ExtractSeoUseCase(seo_service=seo_service)
            dur = float(raw_structure.get("total_duration_sec") or 0)
            vd_sec = dur if dur >= 5.0 else None
            seo_resp = await use_case.execute(joined, str(current_user.id), video_duration_seconds=vd_sec)
        except ValueError as e:
            seo_err = str(e)
            logger.info("enrich_channel_model_video SEO skip: %s", e)
        except Exception as e:
            seo_err = str(e) or "Falha na extração SEO."
            logger.warning("enrich_channel_model_video SEO error: %s", e, exc_info=True)

    return ChannelVideoEnrichResponse(
        video_id=body.video_id.strip(),
        transcript_available=True,
        transcript_error=None,
        structure=structure,
        seo=seo_resp,
        seo_error=seo_err,
    )


@router.get("/model/video-comments/{video_id}", response_model=ChannelVideoCommentsResponse)
def get_channel_model_video_comments(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Amostra de comentários (relevância) para intenção da comunidade — exige API YouTube do utilizador."""
    _require_channel_model_plan(current_user)
    api_key = get_user_youtube_api_key(db, current_user)
    if not api_key or len(api_key.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure a API do YouTube em Configurações > Configuração de Dados Híbridos.",
        )

    vid = (video_id or "").strip()
    rows = fetch_top_video_comments(vid, api_key, max_results=25)
    if not rows:
        return ChannelVideoCommentsResponse(
            video_id=vid,
            items=[],
            unavailable_reason="Sem comentários ou comentários desativados; verifique quota da API ou permissões do vídeo.",
        )
    return ChannelVideoCommentsResponse(
        video_id=vid,
        items=[VideoCommentSampleItem(text=r["text"], author=r.get("author") or "") for r in rows],
        unavailable_reason=None,
    )


# ===== ENDPOINTS DE RANKING (SocialBlade-style) =====

@router.get("/ranking", response_model=RankingListResponse)
def get_channel_ranking(
    category: Optional[str] = Query(None, description="Filtrar por categoria"),
    country: Optional[str] = Query(None, description="Filtrar por país"),
    min_subscribers: Optional[int] = Query(None, description="Número mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Número máximo de inscritos"),
    sort_by: Optional[str] = Query("subscribers", description="Ordenar por: subscribers, views, growth, grade"),
    order: Optional[str] = Query("desc", description="Ordem: asc, desc"),
    limit: Optional[int] = Query(50, description="Limite de resultados"),
    offset: Optional[int] = Query(0, description="Offset para paginação"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca ranking de canais com filtros avançados."""
    try:
        use_case = GetChannelRankingUseCase(db)
        return use_case.execute(
            user_id=str(current_user.id),
            category=category,
            country=country,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            sort_by=sort_by,
            order=order,
            limit=limit or 50,
            offset=offset or 0,
        )
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar ranking: {str(e)}"
        )


@router.get("/{channel_id}/grade", response_model=ChannelGradeResponse)
def get_channel_grade(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calcula grade/nota do canal baseado em múltiplos fatores."""
    try:
        use_case = GetChannelGradeUseCase(db)
        return use_case.execute(channel_id, current_user.id)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao calcular grade: {str(e)}"
        )


@router.get("/{channel_id}/similar")
def get_similar_channels(
    channel_id: str,
    limit: Optional[int] = Query(10, description="Limite de canais similares"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca canais similares baseado em categoria e tamanho."""
    try:
        use_case = GetSimilarChannelsUseCase(db)
        return use_case.execute(channel_id, current_user.id, limit or 10)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar canais similares: {str(e)}"
        )


@router.get("/compare")
def compare_channels(
    channel1: str = Query(..., description="ID do primeiro canal"),
    channel2: str = Query(..., description="ID do segundo canal"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compara dois canais lado a lado."""
    try:
        use_case = CompareChannelsUseCase(db)
        return use_case.execute(channel1, channel2, current_user.id)
    except (HTTPException, DomainException):
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao comparar canais: {str(e)}"
        )
