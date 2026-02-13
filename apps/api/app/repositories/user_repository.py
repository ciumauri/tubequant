from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: UUID) -> User | None:
        stmt = select(User).where(User.id == user_id).where(User.deleted_at.is_(None))
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email).where(User.deleted_at.is_(None))
        return self.db.scalar(stmt)

    def get_all_users(self) -> list:
        """Retorna todos os usuários ativos (não deletados). Usado por workers."""
        stmt = select(User).where(User.deleted_at.is_(None)).order_by(User.created_at)
        return list(self.db.scalars(stmt).all())

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update(self, user: User) -> User:
        self.db.commit()
        self.db.refresh(user)
        return user

    def soft_delete(self, user: User) -> None:
        """Soft delete: marca deleted_at para que o usuário não possa mais fazer login."""
        user.deleted_at = datetime.now(timezone.utc)
        self.db.commit()
