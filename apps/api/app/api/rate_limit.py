"""Rate limiter por IP para endpoints de geração (imagem, script). Anti-abuso mesmo com BYOK."""
import logging
import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, HTTPException, status

logger = logging.getLogger(__name__)

# 10 gerações por minuto por IP
GENERATION_LIMIT_PER_MINUTE = 10
WINDOW_SECONDS = 60

_store: dict[str, list[float]] = defaultdict(list)
_lock = Lock()


def _get_client_ip(request: Request) -> str:
    """IP do cliente; respeita X-Forwarded-For quando atrás de proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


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


def rate_limit_generation(request: Request) -> None:
    """
    Dependency: limita a GENERATION_LIMIT_PER_MINUTE requisições por minuto por IP.
    Levanta HTTP 429 se exceder. Use em endpoints de geração de imagem e script.
    """
    ip = _get_client_ip(request)
    count = _prune_and_count(ip)
    if count >= GENERATION_LIMIT_PER_MINUTE:
        logger.warning("Rate limit exceeded for IP %s: %s requests in window", ip, count)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="O motor está superaquecido! Tente novamente em cerca de 1 minuto.",
        )
    _record_request(ip)
