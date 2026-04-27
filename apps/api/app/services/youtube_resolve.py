"""
Resolve YouTube handle (@nome) para Channel ID (UC...) via Data API v3.
Cache opcional em Redis (24h) para reduzir chamadas à API.
"""
import json
import logging
import time
from typing import Optional

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
CHANNEL_ID_PATTERN = "UC"  # IDs oficiais começam com UC e têm 24 caracteres no total
CACHE_TTL_SECONDS = 86400  # 24h
CACHE_KEY_PREFIX = "tubequant:channel_details:"

_YOUTUBE_HTTP_ATTEMPTS = 4
_YOUTUBE_HTTP_BACKOFF_START = 1.2


def _http_get_sync_with_retries(
    client: httpx.Client,
    url: str,
    *,
    params: dict,
) -> httpx.Response:
    """GET com retries para falhas transitórias (Docker/rede: errno 101, timeouts)."""
    delay = _YOUTUBE_HTTP_BACKOFF_START
    last_exc: BaseException | None = None
    for attempt in range(_YOUTUBE_HTTP_ATTEMPTS):
        try:
            return client.get(url, params=params)
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.ConnectTimeout) as e:
            last_exc = e
            logger.warning(
                "youtube_resolve: GET %s falhou (%s), tentativa %s/%s",
                url,
                type(e).__name__,
                attempt + 1,
                _YOUTUBE_HTTP_ATTEMPTS,
            )
            if attempt < _YOUTUBE_HTTP_ATTEMPTS - 1:
                time.sleep(delay)
                delay = min(delay * 1.65, 10.0)
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "Não foi possível ligar à YouTube Data API (rede temporariamente indisponível). "
            "Tente de novo em alguns segundos. Se persistir, verifique DNS/rede do servidor ou do container."
        ),
    ) from last_exc


def _get_redis_client():
    """Retorna cliente Redis se redis_url estiver configurado, senão None."""
    url = (settings.redis_url or "").strip()
    if not url:
        return None
    try:
        import redis
        return redis.from_url(url, decode_responses=True)
    except Exception as e:
        logger.debug("Redis não disponível para cache: %s", e)
        return None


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


def resolve_handle_to_channel_id(handle: str, api_key: Optional[str] = None) -> str:
    """
    Resolve um handle do YouTube (ex: codigofontetv ou @codigofontetv) para o Channel ID (UC...).
    Requer API key válida.
    """
    handle = normalize_handle(handle)
    if not handle:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Handle do canal não pode ser vazio",
        )

    # Se não foi passada API key, usa a do settings (fallback)
    if not api_key:
        api_key = (settings.youtube_api_key or "").strip()

    if not api_key or len(api_key.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.",
        )

    params = {"part": "id", "forHandle": handle, "key": api_key.strip()}
    with httpx.Client(timeout=15.0) as client:
        resp = _http_get_sync_with_retries(client, CHANNELS_URL, params=params)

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


def get_channel_details(channel_id: str, api_key: Optional[str] = None) -> dict:
    """
    Busca título, thumbnail, custom_url, sub_count, view_count, video_count na YouTube Data API v3.
    Usa cache Redis (24h) se REDIS_URL estiver configurado.
    """
    if not is_channel_id(channel_id):
        raise ValueError("channel_id inválido")

    # Se não foi passada API key, usa a do settings (fallback)
    if not api_key:
        api_key = (settings.youtube_api_key or "").strip()
    
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.",
        )
    
    # Tentar cache Redis primeiro
    client = _get_redis_client()
    if client:
        try:
            cached = client.get(f"{CACHE_KEY_PREFIX}{channel_id}")
            if cached:
                data = json.loads(cached)
                data.setdefault("topic_ids", [])
                return data
        except Exception as e:
            logger.debug("Cache Redis get falhou: %s", e)
    
    params = {
        "part": "snippet,statistics,topicDetails",
        "id": channel_id,
        "key": api_key,
    }
    with httpx.Client(timeout=15.0) as client:
        resp = _http_get_sync_with_retries(client, CHANNELS_URL, params=params)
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
                    "Chamadas à YouTube Data API v3 estão bloqueadas. "
                    "Habilite a API e/ou libere a chave para YouTube Data API v3."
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
            detail="Canal não encontrado na YouTube API",
        )
    item = items[0]
    snippet = item.get("snippet") or {}
    statistics = item.get("statistics") or {}
    thumbnails = snippet.get("thumbnails") or {}
    thumb_default = thumbnails.get("default") or thumbnails.get("medium") or thumbnails.get("high") or {}
    sub_count_str = statistics.get("subscriberCount") or "0"
    view_count_str = statistics.get("viewCount") or "0"
    video_count_str = statistics.get("videoCount") or "0"
    try:
        sub_count = int(sub_count_str)
    except (TypeError, ValueError):
        sub_count = 0
    try:
        view_count = int(view_count_str)
    except (TypeError, ValueError):
        view_count = 0
    try:
        video_count = int(video_count_str)
    except (TypeError, ValueError):
        video_count = 0
    topic_ids = (item.get("topicDetails") or {}).get("topicIds") or []
    if not isinstance(topic_ids, list):
        topic_ids = []

    result = {
        "title": (snippet.get("title") or "").strip() or None,
        "thumbnail_url": (thumb_default.get("url") or "").strip() or None,
        "custom_url": (snippet.get("customUrl") or "").strip() or None,
        "sub_count": sub_count,
        "view_count": view_count,
        "video_count": video_count,
        "topic_ids": topic_ids,
    }
    if client:
        try:
            client.setex(
                f"{CACHE_KEY_PREFIX}{channel_id}",
                CACHE_TTL_SECONDS,
                json.dumps(result, ensure_ascii=False),
            )
        except Exception as e:
            logger.debug("Cache Redis set falhou: %s", e)
    return result