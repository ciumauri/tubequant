import secrets

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from app.core.database import get_db
from app.core.auth import create_access_token
from app.models.user import User, UserRole
from app.services.google_oauth_service import get_oauth_service

router = APIRouter(prefix="/api/auth/google", tags=["google-oauth"])


@router.get("/authorization-url")
def get_google_authorization_url(db: Session = Depends(get_db)):
    state = secrets.token_urlsafe(32)
    oauth_service = get_oauth_service()
    auth_url = oauth_service.get_authorization_url(state)
    return {"authorization_url": auth_url, "state": state}


@router.post("/callback")
def handle_google_callback(
    code: str = Query(..., description="Código de autorização do Google"),
    state: str = Query("", description="Token de estado CSRF (opcional)"),
    db: Session = Depends(get_db),
):
    oauth_service = get_oauth_service()
    try:
        tokens = oauth_service.exchange_code_for_tokens(code)
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nenhum access token recebido",
            )
        user_info = oauth_service.get_user_info(access_token)
        email = user_info.get("email")
        if not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email não retornado pelo Google",
            )

        user = db.query(User).filter_by(email=email).first()
        if not user:
            now = datetime.now(timezone.utc)
            user = User(
                email=email,
                password_hash=None,
                role=UserRole.USER,
                subscription_plan="starter",
                trial_ends_at=now + timedelta(days=7),  # 7 dias grátis para Starter
            )
            db.add(user)

        user.google_access_token = access_token
        user.google_refresh_token = tokens.get("refresh_token")
        expires_in = tokens.get("expires_in", 3600)
        user.google_token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        db.commit()
        db.refresh(user)

        token_data = {"sub": str(user.id), "email": user.email, "role": user.role.value}
        app_access_token = create_access_token(token_data)
        trial_ends_at = getattr(user, "trial_ends_at", None)
        return {
            "success": True,
            "access_token": app_access_token,
            "user": {
                "id": str(user.id),
                "email": user.email,
                "role": user.role.value,
                "subscription_plan": getattr(user, "subscription_plan", None) or "starter",
                "trial_ends_at": trial_ends_at.isoformat() if trial_ends_at else None,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao processar autenticação: {str(e)}",
        ) from e
