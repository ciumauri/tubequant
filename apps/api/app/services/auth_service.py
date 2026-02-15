from datetime import datetime, timezone, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.schemas.user import UserCreate, UserLogin, PasswordChange, DeleteAccountRequest


class AuthService:
    def __init__(self, db: Session):
        self.repository = UserRepository(db)
        self.channel_repo = ChannelRepository(db)
        self.video_repo = VideoRepository(db)

    def register_user(self, user_data: UserCreate) -> User:
        existing = self.repository.get_by_email(user_data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email já cadastrado",
            )
        now = datetime.now(timezone.utc)
        user = User(
            email=user_data.email,
            password_hash=get_password_hash(user_data.password),
            role=UserRole.USER,
            subscription_plan="starter",
            trial_ends_at=now + timedelta(days=7),  # 7 dias grátis para Starter
        )
        return self.repository.create(user)

    def authenticate_user(self, login_data: UserLogin) -> dict:
        user = self.repository.get_by_email(login_data.email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email ou senha incorretos",
            )
        if not verify_password(login_data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email ou senha incorretos",
            )
        token_data = {"sub": str(user.id), "email": user.email, "role": user.role.value}
        return {
            "access_token": create_access_token(token_data),
            "refresh_token": create_refresh_token(token_data),
            "token_type": "bearer",
            "user": {
                "id": str(user.id),
                "email": user.email,
                "role": user.role.value,
                "subscription_plan": getattr(user, "subscription_plan", "starter") or "starter",
                "trial_ends_at": user.trial_ends_at.isoformat() if getattr(user, "trial_ends_at", None) else None,
            },
        }

    def get_user_by_id(self, user_id: UUID) -> User | None:
        return self.repository.get_by_id(user_id)

    def change_password(self, user_id: UUID, data: PasswordChange) -> None:
        user = self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
        if not user.password_hash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conta vinculada ao Google não possui senha. Use o login com Google.",
            )
        if not verify_password(data.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Senha atual incorreta",
            )
        user.password_hash = get_password_hash(data.new_password)
        self.repository.update(user)

    def export_user_data(self, user_id: UUID) -> dict:
        """Retorna dados do usuário para exportação (canais, contagem de vídeos)."""
        user = self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
        channel_tuples = self.channel_repo.list_by_user_id(user_id)
        channel_ids = [c.id for c, _ in channel_tuples]
        total_videos = self.video_repo.count_by_channel_ids(channel_ids) if channel_ids else 0
        return {
            "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "user": {
                "id": str(user.id),
                "email": user.email,
                "role": user.role.value,
                "subscription_plan": getattr(user, "subscription_plan", None) or "starter",
                "trial_ends_at": user.trial_ends_at.isoformat() if getattr(user, "trial_ends_at", None) else None,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            },
            "channels": [
                {
                    "id": c.id,
                    "title": c.title,
                    "custom_url": c.custom_url,
                    "category": cat,
                    "sub_count": c.sub_count,
                    "view_count": c.view_count,
                    "video_count": c.video_count,
                    "avg_views_baseline": c.avg_views_baseline,
                }
                for c, cat in channel_tuples
            ],
            "total_videos": total_videos,
        }

    def delete_account(self, user_id: UUID, data: DeleteAccountRequest) -> None:
        """Exclui a conta do usuário (soft delete). Exige confirmação e senha (se houver)."""
        user = self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
        if not data.confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Marque a confirmação para excluir sua conta",
            )
        if user.password_hash:
            if not data.password:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Informe sua senha para confirmar a exclusão",
                )
            if not verify_password(data.password, user.password_hash):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Senha incorreta",
                )
        self.repository.soft_delete(user)
