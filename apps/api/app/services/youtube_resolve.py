"""
Resolve YouTube handle (@nome) para Channel ID (UC...) via Data API v3.
"""
import httpx
from fastapi import HTTPException, status

from app.core.config import settings

CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
CHANNEL_ID_PATTERN = "UC"  # IDs oficiais começam com UC e têm 24 caracteres no total


def is_channel_id(value: str) -> bool:
    """Retorna True se value já for um YouTube Channel ID (UC + 22 caracteres)."""
    if not value or len(value) != 24:
        return False
    return value.startswith("UC") and all(c.isalnum() or c in "-_" for c in value[2:])


def normalize_handle(handle: str) -> str:
    """Remove @ do início, se existir."""
    s = (handle or "").strip()
    if s.startswith("@"):
        return s[1:]
    return s


def resolve_handle_to_channel_id(handle: str) -> str:
    """
    Resolve um handle do YouTube (ex: codigofontetv ou @codigofontetv) para o Channel ID (UC...).
    Requer YOUTUBE_API_KEY configurado.
    """
    handle = normalize_handle(handle)
    if not handle:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Handle do canal não pode ser vazio",
        )

    api_key = (settings.youtube_api_key or "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resolução de handle não disponível (YOUTUBE_API_KEY não configurada)",
        )

    params = {"part": "id", "forHandle": handle, "key": api_key}
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(CHANNELS_URL, params=params)

    if resp.status_code != 200:
        try:
            err = resp.json()
            msg = err.get("error", {}).get("message", resp.text)
        except Exception:
            msg = resp.text
        if "blocked" in msg.lower() or "V3DataChannelService" in msg:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Chamadas à YouTube Data API v3 estão bloqueadas. Confira: (1) A API está ativa no projeto: "
                    "https://console.cloud.google.com/apis/library/youtube.googleapis.com "
                    "(2) A chave usada em YOUTUBE_API_KEY tem permissão para essa API: em Credenciais → edite a chave → "
                    "em 'Restrições de API' escolha 'Restringir chave' e inclua 'YouTube Data API v3' na lista. "
                    "Se a chave for só para Gemini/outras APIs, crie uma chave nova só para YouTube ou libere YouTube na chave atual."
                ),
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Erro ao consultar YouTube API: {msg}",
        )

    data = resp.json()
    items = data.get("items") or []
    if not items:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Canal com handle @{handle} não encontrado",
        )

    channel_id = items[0].get("id")
    if not channel_id or not is_channel_id(channel_id):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Resposta inválida da YouTube API",
        )
    return channel_id
