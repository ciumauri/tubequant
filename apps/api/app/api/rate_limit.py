"""Rate limiter por IP para endpoints de geração (imagem, script). Anti-abuso mesmo com BYOK.

Em produção com várias réplicas da API, use Redis (REDIS_URL + ENABLE_REDIS): o limite é global por IP.
Sem Redis, cada processo mantém o seu próprio contador em memória.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict
from threading import Lock
from typing import Any

from fastapi import Request, HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

# 10 gerações por minuto por IP
GENERATION_LIMIT_PER_MINUTE = 10
WINDOW_SECONDS = 60

_store: dict[str, list[float]] = defaultdict(list)
_lock = Lock()

_redis_client: Any | None = None
_redis_unavailable: bool = False


def _get_client_ip(request: Request) -> str:
    """IP do cliente; respeita X-Forwarded-For quando atrás de proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


def _get_redis_for_rate_limit():
    """Cliente Redis para rate limit, ou None para usar memória."""
    global _redis_client, _redis_unavailable
    if _redis_unavailable:
        return None
    if _redis_client is not None:
        return _redis_client
    if not getattr(settings, "enable_redis", True):
        _redis_unavailable = True
        return None
    url = (settings.redis_url or "").strip()
    if not url:
        _redis_unavailable = True
        return None
    try:
        import redis

        client = redis.from_url(url, decode_responses=True)
        client.ping()
        _redis_client = client
        logger.info("Rate limit de geração: usando Redis (limite global entre réplicas)")
        return _redis_client
    except Exception as e:
        logger.warning(
            "Rate limit de geração: Redis indisponível (%s); limite por processo em memória",
            e,
        )
        _redis_unavailable = True
        return None


def _prune_and_count(ip: str) -> int:
    now = time.monotonic()
    cutoff = now - WINDOW_SECONDS
    with _lock:
        times = _store[ip]
        _store[ip] = [t for t in times if t > cutoff]
        return len(_store[ip])


def _record_request(ip: str) -> None:
    with _lock:
        _store[ip].append(time.monotonic())


def _raise_limit(ip: str, count: int) -> None:
    logger.warning("Rate limit exceeded for IP %s: %s requests in window", ip, count)
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="O motor está superaquecido! Tente novamente em cerca de 1 minuto.",
    )


def _rate_limit_redis(client: Any, ip: str) -> None:
    """Janela deslizante com sorted set (scores = timestamp unix)."""
    key = f"tubequant:ratelimit:generation:{ip}"
    now = time.time()
    cutoff = now - WINDOW_SECONDS
    member = uuid.uuid4().hex

    pipe = client.pipeline()
    pipe.zremrangebyscore(key, "-inf", cutoff)
    pipe.zcard(key)
    _, count = pipe.execute()

    if count >= GENERATION_LIMIT_PER_MINUTE:
        _raise_limit(ip, count)

    pipe = client.pipeline()
    pipe.zadd(key, {member: now})
    pipe.expire(key, WINDOW_SECONDS + 15)
    pipe.execute()


def _rate_limit_memory(ip: str) -> None:
    count = _prune_and_count(ip)
    if count >= GENERATION_LIMIT_PER_MINUTE:
        _raise_limit(ip, count)
    _record_request(ip)


def rate_limit_generation(request: Request) -> None:
    """
    Dependency: limita a GENERATION_LIMIT_PER_MINUTE requisições por minuto por IP.
    Levanta HTTP 429 se exceder. Use em endpoints de geração de imagem e script.
    """
    ip = _get_client_ip(request)
    client = _get_redis_for_rate_limit()
    if client is not None:
        try:
            _rate_limit_redis(client, ip)
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("Redis rate limit erro inesperado, fallback memória: %s", e)
    _rate_limit_memory(ip)
