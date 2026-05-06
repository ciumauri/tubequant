from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, field_validator

from app.models.user import UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("A senha deve ter pelo menos 6 caracteres")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("A nova senha deve ter pelo menos 6 caracteres")
        return v


class UserResponse(BaseModel):
    id: str
    email: str
    role: str
    subscription_plan: str = "starter"
    trial_ends_at: str | None = None  # ISO datetime; null se não estiver em trial

    class Config:
        from_attributes = True


class DeleteAccountRequest(BaseModel):
    """Confirmação para excluir conta. Obrigatório para contas com senha."""

    password: str | None = None
    confirm: bool = False


class AdminUserResponse(BaseModel):
    """Resposta de usuário para painel admin."""

    id: UUID
    email: str
    role: UserRole
    subscription_plan: str = "starter"
    trial_ends_at: datetime | None = None
    trial_active: bool = False
    billing_sessions_total: int = 0
    billing_fulfilled_count: int = 0
    last_fulfilled_payment_at: datetime | None = None
    created_at: datetime

    class Config:
        from_attributes = True
