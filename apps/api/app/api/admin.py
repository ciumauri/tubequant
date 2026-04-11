"""
API de administração: listagem e exclusão de usuários, configuração de módulos do sidebar.
Acesso restrito a role ADMIN.
"""

import os

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.database import get_db
from app.api.dependencies import get_current_user, get_current_admin_user
from pydantic import BaseModel, Field
from app.models.user import User, UserRole, SubscriptionPlan
from app.models.sidebar_module_visibility import SidebarModuleVisibility
from app.repositories.user_repository import UserRepository
from app.schemas.user import AdminUserResponse
from app.services.platform_settings_service import (
    clear_video_render_strategy,
    get_video_render_strategy_admin_view,
    set_video_render_strategy,
)
from app.services.video_runpod_integration_service import (
    clear_runpod_integration,
    get_runpod_integration_for_admin,
    merge_runpod_integration_patch,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])

# Page IDs editáveis (mesma lista de sidebar_modules.ALL_PAGE_IDS para consistência). Inglês.
ADMIN_SIDEBAR_PAGE_IDS = [
    "dashboard", "my-launches", "keyword-analyzer", "niches", "explore-niches",
    "channel-stats", "insights", "ranking",
    "title-bank", "channel-discovery", "channel-tracker", "content-generator",
    "music-studio", "earnings-estimator",
    "billing", "settings", "help",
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
    return {
        "items": [AdminUserResponse.model_validate(u) for u in users],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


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
    return AdminUserResponse.model_validate(user)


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
    """Estratégia efetiva e se veio da tabela platform_settings ou só do .env."""

    video_render_strategy: str
    source: str  # database | environment


class VideoRenderSettingsUpdate(BaseModel):
    video_render_strategy: str


@router.get("/video-render-settings", response_model=VideoRenderSettingsResponse)
def get_video_render_settings(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Lê a estratégia de renderização de vídeo (admin). Valor na BD sobrescreve VIDEO_RENDER_STRATEGY do .env."""
    eff, src = get_video_render_strategy_admin_view(db)
    return VideoRenderSettingsResponse(video_render_strategy=eff, source=src)


@router.put("/video-render-settings", response_model=VideoRenderSettingsResponse)
def put_video_render_settings(
    body: VideoRenderSettingsUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Persiste a estratégia em platform_settings."""
    try:
        eff = set_video_render_strategy(db, body.video_render_strategy)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return VideoRenderSettingsResponse(video_render_strategy=eff, source="database")


@router.delete("/video-render-settings", response_model=VideoRenderSettingsResponse)
def delete_video_render_settings_override(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Remove o override na BD; volta a usar apenas VIDEO_RENDER_STRATEGY do ambiente."""
    clear_video_render_strategy(db)
    eff, src = get_video_render_strategy_admin_view(db)
    return VideoRenderSettingsResponse(video_render_strategy=eff, source=src)


class VideoRunpodIntegrationResponse(BaseModel):
    """Campos salvos no banco (vazios = usar .env). Segredos só indicam se estão definidos."""

    api_public_base_url: str = ""
    runpod_serverless_endpoint_id: str = ""
    runpod_pod_template_id: str = ""
    runpod_rest_base_url: str = ""
    runpod_serverless_api_base_url: str = ""
    runpod_pod_render_path: str = ""
    runpod_pod_http_port: int | None = None
    runpod_pod_poll_interval_seconds: float | None = None
    runpod_pod_startup_timeout_seconds: int | None = None
    runpod_api_key_configured: bool = False
    video_runpod_webhook_secret_configured: bool = False


class VideoRunpodIntegrationUpdate(BaseModel):
    """Campos omitidos não alteram. String vazia ou null remove o valor do banco (volta ao .env)."""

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


@router.get("/video-runpod-integration", response_model=VideoRunpodIntegrationResponse)
def get_video_runpod_integration(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Integração RunPod + URL pública (webhook). Valores no banco sobrescrevem o .env."""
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


@router.delete("/video-runpod-integration", response_model=VideoRunpodIntegrationResponse)
def delete_video_runpod_integration(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Remove toda a integração RunPod gravada no banco (volta 100% ao .env)."""
    clear_runpod_integration(db)
    data = get_runpod_integration_for_admin(db)
    return VideoRunpodIntegrationResponse.model_validate(data)


class StockVideoPipelineInfoResponse(BaseModel):
    """Estado das chaves stock (Pexels/Pixabay/Freepik) no processo da API — só metadados, sem segredos."""

    pexels_configured: bool
    pixabay_configured: bool
    freepik_configured: bool
    documentation_repo_path: str = "docs/STOCK_VIDEO_PIPELINE.md"
    worker_script: str = "workers/stock_video_worker.py"
    docker_compose_service: str = "stock_video_worker"
    kit_viral_note: str = (
        "Com VIDEO_RENDER_STRATEGY=local_stock o POST /api/video/generate-from-json usa clipes de stock no Celery: "
        "ordem aleatória entre Pexels, Pixabay e Freepik (só os com chave), com fallback se uma fonte não tiver resultado."
    )


@router.get("/stock-video-pipeline", response_model=StockVideoPipelineInfoResponse)
def get_stock_video_pipeline_info(current_user: User = Depends(get_current_admin_user)):
    """
    Informação para o painel Admin Vídeo: chaves stock configuradas no processo da API e ponteiros para doc/worker.
    Não expõe valores de API keys.
    """
    return StockVideoPipelineInfoResponse(
        pexels_configured=bool((os.getenv("PEXELS_API_KEY") or "").strip()),
        pixabay_configured=bool((os.getenv("PIXABAY_API_KEY") or "").strip()),
        freepik_configured=bool((os.getenv("FREEPIK_API_KEY") or "").strip()),
    )
