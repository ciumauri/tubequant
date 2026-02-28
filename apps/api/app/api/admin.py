"""
API de administração: listagem e exclusão de usuários.
Acesso restrito a role ADMIN.
"""

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.database import get_db
from app.api.dependencies import get_current_user, get_current_admin_user
from pydantic import BaseModel
from app.models.user import User, UserRole, SubscriptionPlan
from app.repositories.user_repository import UserRepository
from app.schemas.user import AdminUserResponse

router = APIRouter(prefix="/api/admin", tags=["admin"])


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
