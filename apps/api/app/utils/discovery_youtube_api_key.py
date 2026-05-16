"""Chave YouTube permitida para jobs globais do índice discovery (nunca BYOK de utilizador pagante)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User, UserRole
from app.utils.youtube_api import get_user_youtube_api_key


def get_platform_youtube_api_key_for_discovery(db: Session) -> str | None:
    """
    Ordem: ``YOUTUBE_API_KEY`` do servidor → BYOK YouTube do utilizador **ADMIN** da plataforma.
    Não usa chave de híbridos de utilizadores comuns (outliers são feature paga global).
    """
    server = (settings.youtube_api_key or "").strip()
    if server and len(server) >= 10:
        return server

    admin = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN)
        .order_by(User.created_at.asc())
        .first()
    )
    if admin:
        admin_key = get_user_youtube_api_key(db, admin)
        if admin_key and len(admin_key.strip()) >= 10:
            return admin_key.strip()
    return None
