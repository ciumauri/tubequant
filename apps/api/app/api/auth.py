from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, PasswordChange, DeleteAccountRequest
from app.api.dependencies import get_current_user
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user_to_response(user):
    return UserResponse(
        id=str(user.id),
        email=user.email,
        role=user.role.value,
        subscription_plan=getattr(user, "subscription_plan", None) or "starter",
        trial_ends_at=user.trial_ends_at.isoformat() if getattr(user, "trial_ends_at", None) else None,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    service = AuthService(db)
    user = service.register_user(user_data)
    return _user_to_response(user)


@router.post("/login")
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    service = AuthService(db)
    return service.authenticate_user(login_data)


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return _user_to_response(current_user)


@router.patch("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Altera a senha do usuário. Requer senha atual. Contas só Google não têm senha."""
    service = AuthService(db)
    service.change_password(current_user.id, data)


@router.get("/me/export")
def export_my_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exporta dados do usuário (perfil, canais, contagem de vídeos) em JSON."""
    service = AuthService(db)
    return service.export_user_data(current_user.id)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    data: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exclui a conta do usuário (soft delete). Exige confirmação e senha (contas com senha)."""
    service = AuthService(db)
    service.delete_account(current_user.id, data)
