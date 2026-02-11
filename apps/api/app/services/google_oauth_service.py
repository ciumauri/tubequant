"""
Serviço Google OAuth 2.0 para login com Google
"""
import logging
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v2/userinfo"


class GoogleOAuthService:
    def __init__(self) -> None:
        self.client_id = settings.google_oauth_client_id or ""
        self.client_secret = settings.google_oauth_client_secret or ""
        self.redirect_uri = settings.google_oauth_redirect_uri
        self._timeout = httpx.Timeout(30.0)

    # Escopos: login (openid, email, profile) + YouTube Analytics e canal do usuário
    SCOPES = (
        "openid email profile "
        "https://www.googleapis.com/auth/youtube.readonly "
        "https://www.googleapis.com/auth/yt-analytics.readonly"
    )

    def get_authorization_url(self, state: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": self.SCOPES,
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        return f"https://accounts.google.com/o/oauth2/v2/auth?{qs}"

    def exchange_code_for_tokens(self, code: str) -> dict[str, Any]:
        try:
            payload = {
                "code": code,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "redirect_uri": self.redirect_uri,
                "grant_type": "authorization_code",
            }
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(TOKEN_ENDPOINT, data=payload)
                response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error("Erro ao trocar código por tokens: %s", e)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Erro ao autenticar com Google",
            ) from e

    def get_user_info(self, access_token: str) -> dict[str, Any]:
        try:
            headers = {"Authorization": f"Bearer {access_token}"}
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(USERINFO_ENDPOINT, headers=headers)
                response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error("Erro ao obter userinfo: %s", e)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token Google inválido ou expirado",
            ) from e

    def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        """Obtém novo access_token usando o refresh_token. Retorna dict com access_token, expires_in, etc."""
        try:
            payload = {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            }
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(TOKEN_ENDPOINT, data=payload)
                response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error("Erro ao renovar token: %s", e)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Não foi possível renovar o token Google",
            ) from e


_oauth_service: GoogleOAuthService | None = None


def get_oauth_service() -> GoogleOAuthService:
    global _oauth_service
    if _oauth_service is None:
        _oauth_service = GoogleOAuthService()
    return _oauth_service
