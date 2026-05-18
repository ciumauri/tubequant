"""
API de administração: listagem e exclusão de usuários, configuração de módulos do sidebar.
Acesso restrito a role ADMIN.
"""

from datetime import datetime
from enum import Enum

from fastapi import APIRouter, Depends, File, Query, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.database import get_db
from app.api.dependencies import get_current_user, get_current_admin_user
from typing import Literal, Optional

from pydantic import BaseModel, Field
from app.models.user import User, UserRole, SubscriptionPlan
from app.models.sidebar_module_visibility import SidebarModuleVisibility
from app.repositories.user_repository import UserRepository
from app.schemas.admin_payment_ledger import AdminPaymentLedgerResponse
from app.schemas.user import AdminUserResponse
from app.services.admin_user_billing_summary import (
    billing_summaries_by_user_ids,
    build_admin_user_response,
)
from app.services.payment_ledger_admin_service import list_payment_ledger
from app.core.config import settings as app_settings
from app.integrations.meta_ai_playwright.storage_state_init import (
    resolve_meta_ai_storage_write_path,
    write_meta_ai_storage_state_upload,
)
from app.services.platform_settings_service import (
    build_meta_ai_playwright_admin_response,
    build_provider_catalog_admin_payload,
    build_script_locales_admin_payload,
    set_enabled_script_locale_values,
    get_effective_meta_ai_storage_state_path,
    get_video_embed_subtitles_admin_view,
    get_video_render_strategy_admin_view,
    set_meta_ai_playwright_enabled,
    set_meta_ai_storage_state_path,
    set_video_embed_subtitles,
    set_video_render_strategy,
    get_image_providers_admin_view,
    set_image_provider_cloudflare_enabled,
    set_image_provider_gemini_enabled,
    set_hidden_llm_provider_ids,
    set_hidden_audio_provider_ids,
)
from app.services.stock_video_platform_settings_service import (
    get_stock_video_providers_admin_view,
    merge_stock_video_providers_patch,
)
from app.services.video_runpod_integration_service import (
    get_runpod_integration_for_admin,
    merge_runpod_integration_patch,
)
from app.services.stripe_settings_service import StripeSettingsService
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.payment_routing_service import PaymentRoutingService
from app.schemas.admin_stripe import AdminStripeSettingsResponse, AdminStripeSettingsUpdate
from app.schemas.admin_mercado_pago import (
    AdminMercadoPagoSettingsResponse,
    AdminMercadoPagoSettingsUpdate,
)
from app.schemas.payment_routing import AdminPaymentRoutingResponse, AdminPaymentRoutingUpdate
from app.schemas.admin_plan_prices import AdminPlanPricesResponse, AdminPlanPricesUpdate
from app.services.plan_pricing_service import PlanPricingService
from app.repositories.youtube_video_discovery_cache_repository import YoutubeVideoDiscoveryCacheRepository
from app.services.discovery_job_log_service import list_discovery_job_logs
from app.schemas.admin_discovery_monitor import (
    AdminDiscoveryExcludeVideoResponse,
    AdminDiscoveryJobLogItem,
    AdminDiscoveryJobLogsResponse,
    AdminDiscoveryQueueJobResponse,
    AdminDiscoveryStatsByCountryResponse,
    AdminDiscoveryTaskStatusResponse,
)
from app.schemas.discovery_feed import DiscoveryFeedResponse
from app.pro.application.use_cases.get_discovery_feed import GetDiscoveryFeedUseCase


class AdminDiscoveryQueueableJob(str, Enum):
    warm_discovery_cache_regions = "warm_discovery_cache_regions"
    seed_discovery_popular_queries = "seed_discovery_popular_queries"
    refresh_discovery_cache = "refresh_discovery_cache"
    backfill_discovery_published_at = "backfill_discovery_published_at"

router = APIRouter(prefix="/api/admin", tags=["admin"])

# Page IDs editáveis (mesma lista de sidebar_modules.ALL_PAGE_IDS para consistência). Inglês.
ADMIN_SIDEBAR_PAGE_IDS = [
    "dashboard", "my-launches", "keyword-analyzer", "niches", "explore-niches",
    "channel-stats", "insights", "ranking",
    "title-bank", "channel-discovery", "channel-modeling", "channel-tracker", "content-generator",
    "music-studio", "earnings-estimator",
    "billing", "settings", "help",
    "admin-discovery",
]


@router.get("/users", summary="Listar usuários")
def list_users(
    skip: int = Query(0, ge=0, description="Número de usuários a pular"),
    limit: int = Query(50, ge=1, le=100, description="Limite por página"),
    role: str | None = Query(None, description="Filtro por role: USER ou ADMIN"),
    search_email: str | None = Query(None, description="Buscar por email (substring)"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Lista usuários com paginação e filtros. Requer ADMIN."""
    repo = UserRepository(db)
    users, total = repo.list_all(skip=skip, limit=limit, role=role, search_email=search_email)
    uids = [u.id for u in users]
    summaries = billing_summaries_by_user_ids(db, uids)
    return {
        "items": [build_admin_user_response(u, summaries.get(u.id)) for u in users],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get(
    "/billing-payments",
    response_model=AdminPaymentLedgerResponse,
    summary="Ledger unificado de pagamentos (todos os usuários)",
)
def list_billing_payments_ledger(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    payment_status: str | None = Query(
        None,
        description="Filtrar por estado da sessão: fulfilled ou pending",
    ),
    search_email: str | None = Query(None, description="Substring do email do utilizador"),
    date_from: datetime | None = Query(None, description="Início (ISO 8601), filtro em created_at"),
    date_to: datetime | None = Query(None, description="Fim (ISO 8601), filtro em created_at"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Lista todas as sessões registadas em ``billing_checkout_sessions`` (PIX MP, cartão MP,
    Stripe Checkout, PaymentIntent), com email do utilizador — visão única sem abrir MP/Stripe.
    """
    _ = current_user
    if payment_status and payment_status.strip().lower() not in ("fulfilled", "pending", ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="payment_status deve ser fulfilled, pending ou omitido.",
        )
    ps = payment_status.strip().lower() if payment_status and payment_status.strip() else None
    if ps == "":
        ps = None
    items, total = list_payment_ledger(
        db,
        skip=skip,
        limit=limit,
        payment_status=ps,
        search_email=search_email,
        date_from=date_from,
        date_to=date_to,
    )
    return AdminPaymentLedgerResponse(items=items, total=total, skip=skip, limit=limit)


class UpdatePlanRequest(BaseModel):
    plan: SubscriptionPlan


@router.patch("/users/{user_id}/plan", response_model=AdminUserResponse, summary="Alterar plano do usuário")
def update_user_plan(
    user_id: UUID,
    body: UpdatePlanRequest,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Altera o plano de assinatura de um usuário. Requer ADMIN."""
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    user.subscription_plan = body.plan.value
    db.commit()
    db.refresh(user)
    summ = billing_summaries_by_user_ids(db, [user.id]).get(user.id)
    return build_admin_user_response(user, summ)


@router.delete("/users/{user_id}", status_code=204, summary="Excluir usuário")
def delete_user(
    user_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Exclusão lógica (soft delete). Não permite excluir a si mesmo nem outro ADMIN."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Você não pode excluir a si mesmo.",
        )
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
    if user.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é permitido excluir outro administrador.",
        )
    repo.soft_delete(user)
    return None


class SidebarModulesUpdate(BaseModel):
    modules: dict[str, str]  # page_id -> "hidden" | "test" | "active"


@router.put("/sidebar-modules", response_model=dict[str, str])
def update_sidebar_modules(
    body: SidebarModulesUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Atualiza a visibilidade dos módulos do sidebar. Requer ADMIN."""
    valid = {"hidden", "test", "active"}
    for page_id, vis in body.modules.items():
        if page_id not in ADMIN_SIDEBAR_PAGE_IDS:
            continue
        if vis not in valid:
            continue
        row = db.query(SidebarModuleVisibility).filter(SidebarModuleVisibility.page_id == page_id).first()
        if row:
            row.visibility = vis
        else:
            db.add(SidebarModuleVisibility(page_id=page_id, visibility=vis))
    db.commit()
    # Retornar estado atual
    rows = db.query(SidebarModuleVisibility).filter(SidebarModuleVisibility.page_id.in_(ADMIN_SIDEBAR_PAGE_IDS)).all()
    by_page = {r.page_id: r.visibility for r in rows}
    return {pid: by_page.get(pid, "active") for pid in ADMIN_SIDEBAR_PAGE_IDS}


class VideoRenderSettingsResponse(BaseModel):
    """Estratégia efetiva e se existe valor persistido em platform_settings."""

    video_render_strategy: str
    source: str  # database | environment
    embed_subtitles: bool
    embed_subtitles_source: str  # database | environment


class VideoRenderSettingsUpdate(BaseModel):
    video_render_strategy: str
    embed_subtitles: bool | None = None


@router.get("/video-render-settings", response_model=VideoRenderSettingsResponse)
def get_video_render_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Lê a estratégia de renderização de vídeo e opção de legendas (admin)."""
    eff, src = get_video_render_strategy_admin_view(db)
    emb, emb_src = get_video_embed_subtitles_admin_view(db)
    return VideoRenderSettingsResponse(
        video_render_strategy=eff,
        source=src,
        embed_subtitles=emb,
        embed_subtitles_source=emb_src,
    )


@router.put("/video-render-settings", response_model=VideoRenderSettingsResponse)
def put_video_render_settings(
    body: VideoRenderSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Persiste estratégia e, se enviado, embed_subtitles em platform_settings."""
    try:
        eff = set_video_render_strategy(db, body.video_render_strategy)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if body.embed_subtitles is not None:
        set_video_embed_subtitles(db, body.embed_subtitles)
    strat_src = get_video_render_strategy_admin_view(db)[1]
    emb, emb_src = get_video_embed_subtitles_admin_view(db)
    return VideoRenderSettingsResponse(
        video_render_strategy=eff,
        source=strat_src,
        embed_subtitles=emb,
        embed_subtitles_source=emb_src,
    )


class VideoRunpodIntegrationResponse(BaseModel):
    """Valores efetivos (merge) para o admin; segredos em claro só neste endpoint autenticado."""

    api_public_base_url: str = ""
    runpod_serverless_endpoint_id: str = ""
    runpod_pod_template_id: str = ""
    runpod_rest_base_url: str = ""
    runpod_serverless_api_base_url: str = ""
    runpod_pod_render_path: str = ""
    runpod_pod_http_port: int | None = None
    runpod_pod_poll_interval_seconds: float | None = None
    runpod_pod_startup_timeout_seconds: int | None = None
    runpod_api_key: str = ""
    video_runpod_webhook_secret: str = ""
    runpod_api_key_configured: bool = False
    video_runpod_webhook_secret_configured: bool = False
    # Refinaria de roteiro (LLM Qwen+Granite) — opcional; se script_runpod_api_key vazia, usa runpod_api_key.
    script_runpod_api_key: str = ""
    script_qwen_endpoint_id: str = ""
    script_granite_endpoint_id: str = ""
    script_runpod_serverless_api_base_url: str = ""
    script_runpod_api_key_configured: bool = False
    platform_script_llm_ready: bool = False


class VideoRunpodIntegrationUpdate(BaseModel):
    """Campos omitidos não alteram. String vazia ou null remove o valor guardado no banco para esse campo."""

    api_public_base_url: str | None = Field(default=None)
    runpod_serverless_endpoint_id: str | None = None
    runpod_pod_template_id: str | None = None
    runpod_rest_base_url: str | None = None
    runpod_serverless_api_base_url: str | None = None
    runpod_pod_render_path: str | None = None
    runpod_pod_http_port: int | None = None
    runpod_pod_poll_interval_seconds: float | None = None
    runpod_pod_startup_timeout_seconds: int | None = None
    runpod_api_key: str | None = None
    video_runpod_webhook_secret: str | None = None
    script_runpod_api_key: str | None = None
    script_qwen_endpoint_id: str | None = None
    script_granite_endpoint_id: str | None = None
    script_runpod_serverless_api_base_url: str | None = None


@router.get("/video-runpod-integration", response_model=VideoRunpodIntegrationResponse)
def get_video_runpod_integration(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Integração RunPod + URL pública (webhook)."""
    data = get_runpod_integration_for_admin(db)
    return VideoRunpodIntegrationResponse.model_validate(data)


@router.put("/video-runpod-integration", response_model=VideoRunpodIntegrationResponse)
def put_video_runpod_integration(
    body: VideoRunpodIntegrationUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    patch = body.model_dump(exclude_unset=True)
    merge_runpod_integration_patch(db, patch)
    data = get_runpod_integration_for_admin(db)
    return VideoRunpodIntegrationResponse.model_validate(data)


class StockVideoPipelineSettingsResponse(BaseModel):
    """Stock no admin: toggles, chaves efetivas (só GET para utilizador admin autenticado).

    pexels_configured / pixabay_configured / vecteezy_configured: credenciais definidas (chave ou ID+chave),
    mesmo com a fonte desligada no painel. any_source_configured: pelo menos uma fonte utilizável no runtime
    (inclui modo só vídeo IA com Pixabay/Vecteezy ativados implicitamente quando há credenciais e todos os toggles off).
    """

    pexels_enabled: bool
    pixabay_enabled: bool
    vecteezy_enabled: bool
    stock_broll_ai_only: bool
    ai_only_stock_sources: list[Literal["pixabay", "vecteezy"]]
    vecteezy_account_id: str = ""
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    vecteezy_api_key: str = ""
    pexels_configured: bool
    pixabay_configured: bool
    vecteezy_configured: bool
    any_source_configured: bool
    pexels_api_key_set_in_db: bool
    pixabay_api_key_set_in_db: bool
    vecteezy_api_key_set_in_db: bool
    vecteezy_account_id_set_in_db: bool
    broll_mode: Literal["api", "scraper", "both"] = "api"
    mixkit_enabled: bool = False
    scraper_enabled_sources: list[str] = []
    # Catálogo (id, rótulos) para a UI; novas entradas com novos scrapers.
    scraper_source_catalog: list[dict[str, str]] = []
    scraper_broll_enabled: bool = False
    scraper_broll_enabled_effective: bool = False
    scraper_broll_source: str = "environment"
    broll_priority_note: str = ""
    stock_clip_aspect: Literal["match_output", "landscape", "portrait"] = "match_output"
    stock_clip_aspect_note: str = ""
    documentation_repo_path: str = "docs/STOCK_VIDEO_PIPELINE.md"
    worker_script: str = "workers/stock_video_worker.py"
    docker_compose_service: str = "stock_video_worker"
    kit_viral_note: str = (
        "Com VIDEO_RENDER_STRATEGY=local_stock o Celery usa clipes conforme esta secção: ajuste fontes e chaves aqui. "
        "Filtro só vídeo IA aplica-se a Pixabay e Vecteezy; em modo só-IA pode escolher quais destas duas fontes entram na pesquisa."
    )


class StockVideoProvidersUpdate(BaseModel):
    """omit = manter; string vazia em chave ou ID = remover esse valor do banco."""

    pexels_enabled: bool | None = None
    pixabay_enabled: bool | None = None
    vecteezy_enabled: bool | None = None
    stock_broll_ai_only: bool | None = None
    ai_only_stock_sources: list[Literal["pixabay", "vecteezy"]] | None = None
    pexels_api_key: str | None = None
    pixabay_api_key: str | None = None
    vecteezy_api_key: str | None = None
    vecteezy_account_id: str | None = None
    broll_mode: Literal["api", "scraper", "both"] | None = None
    mixkit_enabled: bool | None = None
    scraper_enabled_sources: list[str] | None = None
    scraper_broll_enabled: bool | None = None
    stock_clip_aspect: Literal["match_output", "landscape", "portrait"] | None = None


@router.get("/stock-video-pipeline", response_model=StockVideoPipelineSettingsResponse)
def get_stock_video_pipeline_info(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Config efetiva (merge). Chaves em claro só para admin (ver UI com olhinho)."""
    data = get_stock_video_providers_admin_view(db)
    return StockVideoPipelineSettingsResponse(**data)


@router.put("/stock-video-pipeline", response_model=StockVideoPipelineSettingsResponse)
def put_stock_video_pipeline_info(
    body: StockVideoProvidersUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    patch = body.model_dump(exclude_unset=True)
    merge_stock_video_providers_patch(db, patch)
    data = get_stock_video_providers_admin_view(db)
    return StockVideoPipelineSettingsResponse(**data)


class MetaAiPlaywrightSettingsResponse(BaseModel):
    """Override em platform_settings com fallback para .env (worker Celery lê a mesma regra via ``get_meta_ai_generation_port(db=…)``)."""

    meta_ai_playwright_enabled: bool
    meta_ai_playwright_enabled_source: Literal["database", "environment"]
    meta_ai_storage_state_path: str
    meta_ai_storage_state_path_source: Literal["database", "environment"]
    meta_ai_storage_state_resolved_path: str
    storage_state_file_exists: bool
    meta_ai_headless: bool
    meta_ai_base_url: str
    meta_ai_celery_queue: str
    documentation_repo_path: str


class MetaAiPlaywrightSettingsUpdate(BaseModel):
    meta_ai_playwright_enabled: bool
    meta_ai_storage_state_path: str = ""


class ImageProvidersSettingsResponse(BaseModel):
    cloudflare_enabled: bool
    cloudflare_enabled_source: Literal["database", "environment"]
    gemini_enabled: bool
    gemini_enabled_source: Literal["database", "environment"]


class ImageProvidersSettingsUpdate(BaseModel):
    cloudflare_enabled: bool
    gemini_enabled: bool


_META_STORAGE_UPLOAD_ERRORS: dict[str, str] = {
    "too_large": "Ficheiro demasiado grande (máx. 4 MB).",
    "invalid_encoding": "O ficheiro não é UTF-8 válido.",
    "invalid_json": "Não é JSON válido.",
    "not_object": "O JSON tem de ser um objecto (formato Playwright).",
    "missing_cookies": "Falta a chave 'cookies'. Exporte com Playwright (ver docs §5.2).",
    "cookies_not_list": "O campo 'cookies' tem de ser uma lista.",
    "origins_not_list": "O campo 'origins', se existir, tem de ser uma lista.",
    "path_empty": "Caminho de destino vazio. Defina o caminho no Admin ou META_AI_STORAGE_STATE_PATH.",
}


@router.get("/meta-ai-playwright", response_model=MetaAiPlaywrightSettingsResponse)
def get_meta_ai_playwright_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Lê configuração efectiva Meta AI (admin)."""
    data = build_meta_ai_playwright_admin_response(db)
    return MetaAiPlaywrightSettingsResponse.model_validate(data)


@router.get("/image-providers", response_model=ImageProvidersSettingsResponse)
def get_image_providers_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Toggles globais de provedores de imagem (Kit Viral)."""
    _ = current_user
    data = get_image_providers_admin_view(db)
    return ImageProvidersSettingsResponse(**data)


@router.put("/image-providers", response_model=ImageProvidersSettingsResponse)
def put_image_providers_settings(
    body: ImageProvidersSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    set_image_provider_cloudflare_enabled(db, bool(body.cloudflare_enabled))
    set_image_provider_gemini_enabled(db, bool(body.gemini_enabled))
    data = get_image_providers_admin_view(db)
    return ImageProvidersSettingsResponse(**data)


class ProviderCatalogLlmItem(BaseModel):
    id: str
    display_name: str
    visible: bool


class ProviderCatalogTtsItem(BaseModel):
    id: str
    name: str
    visible: bool


class ProviderCatalogResponse(BaseModel):
    llm_providers: list[ProviderCatalogLlmItem]
    tts_providers: list[ProviderCatalogTtsItem]
    hidden_llm_provider_ids: list[str]
    hidden_audio_provider_ids: list[str]


class ProviderCatalogUpdate(BaseModel):
    hidden_llm_provider_ids: list[str] = Field(default_factory=list)
    hidden_audio_provider_ids: list[str] = Field(default_factory=list)


@router.get("/provider-catalog", response_model=ProviderCatalogResponse)
def get_provider_catalog(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Catálogo LLM (BYOK) e TTS: visibilidade global. Provedores em `hidden_*` deixam de
    aparecer em `/api/llm/providers` e `/api/audio/providers` para utilizadores.
    """
    _ = current_user
    from app.api.llm import get_llm_service

    llm = get_llm_service(db)
    data = build_provider_catalog_admin_payload(db, llm.get_available_providers())
    return ProviderCatalogResponse.model_validate(data)


@router.put("/provider-catalog", response_model=ProviderCatalogResponse)
def put_provider_catalog(
    body: ProviderCatalogUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    set_hidden_llm_provider_ids(db, body.hidden_llm_provider_ids)
    set_hidden_audio_provider_ids(db, body.hidden_audio_provider_ids)
    from app.api.llm import get_llm_service

    llm = get_llm_service(db)
    data = build_provider_catalog_admin_payload(db, llm.get_available_providers())
    return ProviderCatalogResponse.model_validate(data)


class ScriptLocaleOption(BaseModel):
    value: str
    label: str


class ScriptLocalesAdminResponse(BaseModel):
    catalog: list[ScriptLocaleOption]
    enabled_values: list[str]
    restriction_active: bool
    enabled_values_source: str


class ScriptLocalesAdminUpdate(BaseModel):
    """Whitelist de idiomas para roteiros/lançamentos. Deve incluir pelo menos um código do catálogo."""

    enabled_locale_values: list[str] = Field(..., min_length=1)


@router.get("/script-locales", response_model=ScriptLocalesAdminResponse)
def get_script_locales_admin(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Catálogo completo + valores efetivamente habilitados (subset configurável)."""
    _ = current_user
    raw = build_script_locales_admin_payload(db)
    return ScriptLocalesAdminResponse(
        catalog=[ScriptLocaleOption(**x) for x in raw["catalog"]],
        enabled_values=raw["enabled_values"],
        restriction_active=raw["restriction_active"],
        enabled_values_source=raw["enabled_values_source"],
    )


@router.put("/script-locales", response_model=ScriptLocalesAdminResponse)
def put_script_locales_admin(
    body: ScriptLocalesAdminUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    try:
        set_enabled_script_locale_values(db, body.enabled_locale_values)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    raw = build_script_locales_admin_payload(db)
    return ScriptLocalesAdminResponse(
        catalog=[ScriptLocaleOption(**x) for x in raw["catalog"]],
        enabled_values=raw["enabled_values"],
        restriction_active=raw["restriction_active"],
        enabled_values_source=raw["enabled_values_source"],
    )


@router.put("/meta-ai-playwright", response_model=MetaAiPlaywrightSettingsResponse)
def put_meta_ai_playwright_settings(
    body: MetaAiPlaywrightSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Persiste toggle e caminho do ``storage_state`` Playwright no banco (caminho vazio remove override)."""
    set_meta_ai_playwright_enabled(db, body.meta_ai_playwright_enabled)
    set_meta_ai_storage_state_path(db, body.meta_ai_storage_state_path)
    data = build_meta_ai_playwright_admin_response(db)
    return MetaAiPlaywrightSettingsResponse.model_validate(data)


@router.post("/meta-ai-playwright/storage-state", response_model=MetaAiPlaywrightSettingsResponse)
async def upload_meta_ai_playwright_storage_state(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Grava ``storage_state`` Playwright no caminho efectivo (Admin ou default).
    O login na Meta faz-se noutro sítio (script local ou export manual); aqui só se envia o JSON resultante.
    """
    _ = current_user
    raw = await file.read()
    path = resolve_meta_ai_storage_write_path(
        configured_path=get_effective_meta_ai_storage_state_path(db),
        settings=app_settings,
    )
    try:
        write_meta_ai_storage_state_upload(path, raw)
    except ValueError as exc:
        code = str(exc)
        detail = _META_STORAGE_UPLOAD_ERRORS.get(code, "Não foi possível validar o ficheiro.")
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
            if code == "too_large"
            else status.HTTP_400_BAD_REQUEST,
            detail=detail,
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao gravar no disco (permissões ou caminho).",
        ) from exc

    data = build_meta_ai_playwright_admin_response(db)
    return MetaAiPlaywrightSettingsResponse.model_validate(data)


@router.get(
    "/stripe-settings",
    response_model=AdminStripeSettingsResponse,
    summary="Configuração Stripe (admin)",
)
def get_stripe_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return StripeSettingsService(db).get_public_response()


@router.patch(
    "/stripe-settings",
    response_model=AdminStripeSettingsResponse,
    summary="Atualizar configuração Stripe (admin)",
)
def patch_stripe_settings(
    data: AdminStripeSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return StripeSettingsService(db).update(data)


@router.get(
    "/mercado-pago-settings",
    response_model=AdminMercadoPagoSettingsResponse,
    summary="Configuração Mercado Pago (admin)",
)
def get_mercado_pago_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return MercadoPagoSettingsService(db).get_public_response()


@router.patch(
    "/mercado-pago-settings",
    response_model=AdminMercadoPagoSettingsResponse,
    summary="Atualizar configuração Mercado Pago (admin)",
)
def patch_mercado_pago_settings(
    data: AdminMercadoPagoSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return MercadoPagoSettingsService(db).update(data)


@router.get(
    "/payment-routing",
    response_model=AdminPaymentRoutingResponse,
    summary="Encaminhamento PIX / cartão (admin)",
)
def get_payment_routing(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return PaymentRoutingService(db).get_admin_response()


@router.patch(
    "/payment-routing",
    response_model=AdminPaymentRoutingResponse,
    summary="Atualizar encaminhamento de pagamento (admin)",
)
def patch_payment_routing(
    data: AdminPaymentRoutingUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return PaymentRoutingService(db).update(data)


@router.get(
    "/plan-prices",
    response_model=AdminPlanPricesResponse,
    summary="Preços mensais dos planos (BRL, admin)",
)
def get_plan_prices(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return PlanPricingService(db).get_admin_response()


@router.patch(
    "/plan-prices",
    response_model=AdminPlanPricesResponse,
    summary="Atualizar preços dos planos Starter, Creator e Pro (BRL)",
)
def patch_plan_prices(
    data: AdminPlanPricesUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    try:
        return PlanPricingService(db).update(data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


@router.get(
    "/discovery/index-country-counts",
    response_model=AdminDiscoveryStatsByCountryResponse,
    summary="Contagens do índice discovery por país (admin)",
)
def admin_discovery_index_country_counts(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Mesmo agregado que o dashboard usa para badges de volume (somente ADMIN)."""
    _ = current_user
    total, by_country = YoutubeVideoDiscoveryCacheRepository(db).count_index_by_country()
    return AdminDiscoveryStatsByCountryResponse(total_indexed=total, by_country=by_country)


@router.get(
    "/discovery/index-videos",
    response_model=DiscoveryFeedResponse,
    summary="Lista vídeos do índice global (curadoria admin)",
)
def admin_discovery_index_videos(
    min_z_score: float = Query(0.0, ge=0),
    days_ago: Optional[float] = Query(None, ge=0, le=730),
    q: Optional[str] = Query(None, max_length=200),
    country: Optional[str] = Query(None, min_length=2, max_length=8),
    limit: int = Query(48, ge=1, le=100),
    offset: int = Query(0, ge=0, le=50_000),
    exclude_music: bool = Query(True),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    _ = current_user
    return GetDiscoveryFeedUseCase(db).execute(
        min_z_score=min_z_score,
        days_ago=days_ago,
        limit=limit,
        offset=offset,
        q=q,
        country=(country or "").strip().upper() or None,
        exclude_music=exclude_music,
    )


@router.delete(
    "/discovery/index-videos/{video_id}",
    response_model=AdminDiscoveryExcludeVideoResponse,
    summary="Remove vídeo do índice global (blocklist)",
)
def admin_exclude_discovery_index_video(
    video_id: str,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    vid = (video_id or "").strip()
    if not vid or len(vid) > 32:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="video_id inválido")
    repo = YoutubeVideoDiscoveryCacheRepository(db)
    if not repo.exclude_video_from_index(vid, excluded_by_user_id=str(current_user.id)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="video_id inválido")
    return AdminDiscoveryExcludeVideoResponse(
        ok=True,
        video_id=vid[:32],
        excluded_total=repo.count_excluded(),
    )


@router.get(
    "/discovery/job-logs",
    response_model=AdminDiscoveryJobLogsResponse,
    summary="Últimas linhas de log dos jobs discovery (worker Celery)",
)
def admin_discovery_job_logs(
    limit: int = Query(50, ge=1, le=200),
    job_name: str | None = Query(None, max_length=64, description="Filtrar por nome do job Celery"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Ordem cronológica (mais antigo primeiro) para leitura tipo terminal."""
    _ = current_user
    rows = list_discovery_job_logs(db, limit=limit, job_name=job_name)
    items = [AdminDiscoveryJobLogItem.model_validate(r) for r in reversed(rows)]
    return AdminDiscoveryJobLogsResponse(items=items)


@router.post(
    "/discovery/jobs/{job}",
    response_model=AdminDiscoveryQueueJobResponse,
    summary="Enfileira job discovery no Celery",
)
def admin_queue_discovery_job(
    job: AdminDiscoveryQueueableJob,
    current_user: User = Depends(get_current_admin_user),
):
    """Dispara warm regional, seed de queries populares ou refresh — sem token no browser."""
    _ = current_user
    try:
        from app.discovery.worker import discovery_tasks as discovery_tasks_mod

        mapping = {
            AdminDiscoveryQueueableJob.warm_discovery_cache_regions: discovery_tasks_mod.warm_discovery_cache_regions_task,
            AdminDiscoveryQueueableJob.seed_discovery_popular_queries: discovery_tasks_mod.seed_discovery_popular_queries_task,
            AdminDiscoveryQueueableJob.refresh_discovery_cache: discovery_tasks_mod.refresh_discovery_cache_task,
            AdminDiscoveryQueueableJob.backfill_discovery_published_at: discovery_tasks_mod.backfill_discovery_published_at_task,
        }
        celery_task = mapping[job]
        async_result = celery_task.delay()
        return AdminDiscoveryQueueJobResponse(ok=True, queued=True, task_id=async_result.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Fila Celery indisponível ou erro ao enfileirar: {exc}",
        ) from exc


@router.get(
    "/discovery/tasks/{task_id}/status",
    response_model=AdminDiscoveryTaskStatusResponse,
    summary="Estado Celery de uma tarefa discovery (PENDING = sem worker, etc.)",
)
def admin_discovery_task_status(
    task_id: str,
    current_user: User = Depends(get_current_admin_user),
):
    """Consulta o backend de resultados Redis — não lê discovery_job_logs."""
    _ = current_user
    tid = (task_id or "").strip()
    if not tid or len(tid) > 128:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_id inválido")
    try:
        from app.discovery.worker import discovery_tasks as discovery_tasks_mod

        async_res = discovery_tasks_mod.celery_app.AsyncResult(tid)
        state = async_res.state or "UNKNOWN"
        ready = bool(async_res.ready())
        err: str | None = None
        if async_res.failed():
            try:
                err = str(async_res.result)[:1200]
            except Exception:
                err = "FAILURE"
        return AdminDiscoveryTaskStatusResponse(task_id=tid, state=state, ready=ready, error_message=err)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Não foi possível consultar o estado da tarefa: {exc}",
        ) from exc
