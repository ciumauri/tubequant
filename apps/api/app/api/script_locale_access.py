"""Validação de idioma de roteiro contra catálogo + whitelist do admin."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.script_locale_catalog import resolve_canonical_locale
from app.services.platform_settings_service import get_effective_script_locale_value_set


def resolve_and_check_script_locale(
    db: Session,
    raw: str | None,
    *,
    default: str = "pt-BR",
) -> str:
    """
    Resolve para tag canónica (catálogo) e verifica se o admin habilitou o idioma.
    """
    try:
        tag = resolve_canonical_locale(raw, default=default)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    allowed = get_effective_script_locale_value_set(db)
    if tag not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este idioma não está habilitado pelo administrador da plataforma.",
        )
    return tag
