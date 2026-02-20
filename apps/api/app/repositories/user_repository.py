from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.user import User, UserRole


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

    def list_all(
        self,
        skip: int = 0,
        limit: int = 50,
        role: str | None = None,
        search_email: str | None = None,
    ) -> tuple[list[User], int]:
        """Lista usuários com paginação e filtros. Retorna (lista, total). Exclui deletados."""
        q = select(User).where(User.deleted_at.is_(None))
        count_q = select(func.count()).select_from(User).where(User.deleted_at.is_(None))
        if role:
            try:
                role_enum = UserRole(role)
                q = q.where(User.role == role_enum)
                count_q = count_q.where(User.role == role_enum)
            except ValueError:
                pass
        if search_email and search_email.strip():
            term = f"%{search_email.strip().lower()}%"
            q = q.where(func.lower(User.email).like(term))
            count_q = count_q.where(func.lower(User.email).like(term))
        total = self.db.scalar(count_q) or 0
        q = q.order_by(User.created_at.desc()).offset(skip).limit(limit)
        users = list(self.db.scalars(q).all())
        return users, total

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
