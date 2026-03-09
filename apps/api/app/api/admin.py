"""
API de administração: listagem e exclusão de usuários, configuração de módulos do sidebar.
Acesso restrito a role ADMIN.
"""

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.database import get_db
from app.api.dependencies import get_current_user, get_current_admin_user
from pydantic import BaseModel
from app.models.user import User, UserRole, SubscriptionPlan
from app.models.sidebar_module_visibility import SidebarModuleVisibility
from app.repositories.user_repository import UserRepository
from app.schemas.user import AdminUserResponse

router = APIRouter(prefix="/api/admin", tags=["admin"])

# Page IDs editáveis (mesma lista de sidebar_modules.ALL_PAGE_IDS para consistência).
ADMIN_SIDEBAR_PAGE_IDS = [
    "dashboard", "my-launches", "keyword-analyzer", "niches", "explorar-nichos",
    "channel-stats", "insights", "ranking",
    "banco-titulos", "channel-discovery", "rastreador-canais", "gerador-conteudo",
    "music-studio", "earnings-estimator",
    "billing", "configuracoes", "ajuda",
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
