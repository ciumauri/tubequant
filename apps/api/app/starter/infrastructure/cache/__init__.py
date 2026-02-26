"""
Cache do Starter — camada de infraestrutura.
Re-exporta CacheService e StarterCacheService; factory para criar cache a partir de Redis.
Acesso a cache do Starter deve ser feito via esta camada (não diretamente em app.services.cache_service).
"""
from typing import Optional, Any

from app.services.cache_service import CacheService, StarterCacheService


def create_starter_cache(redis_client: Optional[Any] = None) -> StarterCacheService:
    """Cria StarterCacheService: com Redis se redis_client fornecido, senão sem cache (None)."""
    if redis_client:
        base = CacheService(redis_client)
    else:
        base = None
    return StarterCacheService(base)


__all__ = [
    "CacheService",
    "StarterCacheService",
    "create_starter_cache",
]
