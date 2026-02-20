"""Serviço de cache para recomendações do Starter AI."""
import json
import logging
from typing import Any, Optional, Dict, List
from datetime import datetime, timedelta
import hashlib

logger = logging.getLogger(__name__)


class CacheService:
    """Serviço de cache com fallback para memória."""
    
    def __init__(self, redis_client=None):
        """
        Inicializa o serviço de cache.
        
        Args:
            redis_client: Cliente Redis (opcional). Se None, usa cache em memória.
        """
        self.redis_client = redis_client
        self.memory_cache: Dict[str, Dict[str, Any]] = {}
        self.default_ttl = 3600  # 1 hora em segundos
        
    def _generate_key(self, prefix: str, **kwargs) -> str:
        """Gera uma chave de cache baseada nos parâmetros."""
        key_data = f"{prefix}:{json.dumps(kwargs, sort_keys=True)}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """Obtém valor do cache."""
        try:
            if self.redis_client:
                # Tentar Redis primeiro
                value = self.redis_client.get(key)
                if value:
                    return json.loads(value)
            else:
                # Fallback para memória
                if key in self.memory_cache:
                    cache_item = self.memory_cache[key]
                    if datetime.utcnow() < cache_item['expires_at']:
                        return cache_item['value']
                    else:
                        # Remover item expirado
                        del self.memory_cache[key]
        except Exception as e:
            logger.error(f"Error getting cache key {key}: {e}")
        
        return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Define valor no cache."""
        try:
            ttl = ttl or self.default_ttl
            
            if self.redis_client:
                # Usar Redis
                self.redis_client.setex(
                    key,
                    ttl,
                    json.dumps(value, default=str)
                )
                return True
            else:
                # Fallback para memória
                expires_at = datetime.utcnow() + timedelta(seconds=ttl)
                self.memory_cache[key] = {
                    'value': value,
                    'expires_at': expires_at
                }
                return True
        except Exception as e:
            logger.error(f"Error setting cache key {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Remove chave do cache."""
        try:
            if self.redis_client:
                self.redis_client.delete(key)
            else:
                if key in self.memory_cache:
                    del self.memory_cache[key]
            return True
        except Exception as e:
            logger.error(f"Error deleting cache key {key}: {e}")
            return False
    
    def clear_pattern(self, pattern: str) -> int:
        """Remove chaves que correspondem ao padrão."""
        try:
            if self.redis_client:
                # Usar Redis pattern matching
                keys = self.redis_client.keys(f"*{pattern}*")
                if keys:
                    return self.redis_client.delete(*keys)
                return 0
            else:
                # Fallback para memória
                keys_to_delete = [
                    key for key in self.memory_cache.keys() 
                    if pattern in key
                ]
                for key in keys_to_delete:
                    del self.memory_cache[key]
                return len(keys_to_delete)
        except Exception as e:
            logger.error(f"Error clearing cache pattern {pattern}: {e}")
            return 0
    
    def get_ttl(self, key: str) -> Optional[int]:
        """Obtém TTL restante da chave."""
        try:
            if self.redis_client:
                return self.redis_client.ttl(key)
            else:
                if key in self.memory_cache:
                    cache_item = self.memory_cache[key]
                    remaining = cache_item['expires_at'] - datetime.utcnow()
                    return max(0, int(remaining.total_seconds()))
        except Exception as e:
            logger.error(f"Error getting TTL for key {key}: {e}")
        
        return None


class StarterCacheService:
    """Cache especializado para o Starter AI. Funciona sem Redis (cache_service=None)."""

    def __init__(self, cache_service: Optional[CacheService] = None):
        self.cache = cache_service

    def get_niches_ranking(self, country: str = "BR", limit: int = 20) -> Optional[List[Dict]]:
        """Obtém ranking de nichos do cache."""
        if self.cache is None:
            return None
        key = self.cache._generate_key(
            "niches_ranking",
            country=country,
            limit=limit
        )
        return self.cache.get(key)
    
    def set_niches_ranking(self, country: str, niches: List[Dict], ttl: int = 21600) -> bool:
        """Define ranking de nichos no cache (6 horas)."""
        if self.cache is None:
            return False
        key = self.cache._generate_key(
            "niches_ranking",
            country=country,
            limit=len(niches)
        )
        return self.cache.set(key, niches, ttl)
    
    def get_subniches_ranking(self, niche_id: int, country: str = "BR", limit: int = 20) -> Optional[List[Dict]]:
        """Obtém ranking de subnichos do cache."""
        if self.cache is None:
            return None
        key = self.cache._generate_key(
            "subniches_ranking",
            niche_id=niche_id,
            country=country,
            limit=limit
        )
        return self.cache.get(key)
    
    def set_subniches_ranking(self, niche_id: int, country: str, subniches: List[Dict], ttl: int = 21600) -> bool:
        """Define ranking de subnichos no cache (6 horas)."""
        if self.cache is None:
            return False
        key = self.cache._generate_key(
            "subniches_ranking",
            niche_id=niche_id,
            country=country,
            limit=len(subniches)
        )
        return self.cache.set(key, subniches, ttl)
    
    def get_recommendations(self, goal: str, country: str = "BR", time_hours: Optional[int] = None) -> Optional[Dict]:
        """Obtém recomendações do cache."""
        if self.cache is None:
            return None
        key = self.cache._generate_key(
            "recommendations",
            goal=goal,
            country=country,
            time_hours=time_hours
        )
        return self.cache.get(key)
    
    def set_recommendations(self, goal: str, country: str, time_hours: Optional[int], recommendations: Dict, ttl: int = 3600) -> bool:
        """Define recomendações no cache (1 hora)."""
        if self.cache is None:
            return False
        key = self.cache._generate_key(
            "recommendations",
            goal=goal,
            country=country,
            time_hours=time_hours
        )
        return self.cache.set(key, recommendations, ttl)
    
    def get_video_formats(self, subniche_id: int) -> Optional[List[Dict]]:
        """Obtém formatos de vídeo do cache."""
        if self.cache is None:
            return None
        key = self.cache._generate_key(
            "video_formats",
            subniche_id=subniche_id
        )
        return self.cache.get(key)
    
    def set_video_formats(self, subniche_id: int, formats: List[Dict], ttl: int = 7200) -> bool:
        """Define formatos de vídeo no cache (2 horas)."""
        if self.cache is None:
            return False
        key = self.cache._generate_key(
            "video_formats",
            subniche_id=subniche_id
        )
        return self.cache.set(key, formats, ttl)
    
    def invalidate_niche_cache(self, niche_id: Optional[int] = None) -> int:
        """Invalida cache relacionado a nichos."""
        if self.cache is None:
            return 0
        if niche_id:
            # Invalidar cache específico do niche
            pattern = f"niche_{niche_id}"
        else:
            # Invalidar todo cache de nichos
            pattern = "niches_ranking"
        
        return self.cache.clear_pattern(pattern)
    
    def invalidate_recommendations_cache(self) -> int:
        """Invalida todo cache de recomendações."""
        if self.cache is None:
            return 0
        return self.cache.clear_pattern("recommendations")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do cache."""
        if self.cache is None:
            return {"type": "none", "message": "Cache desabilitado (Redis não disponível)"}
        try:
            if self.cache.redis_client:
                info = self.cache.redis_client.info()
                return {
                    "type": "redis",
                    "connected_clients": info.get("connected_clients", 0),
                    "used_memory": info.get("used_memory_human", "0B"),
                    "keyspace_hits": info.get("keyspace_hits", 0),
                    "keyspace_misses": info.get("keyspace_misses", 0),
                    "hit_rate": self._calculate_hit_rate(info)
                }
            else:
                # Estatísticas do cache em memória
                total_keys = len(self.cache.memory_cache)
                expired_keys = sum(
                    1 for item in self.cache.memory_cache.values()
                    if datetime.utcnow() >= item['expires_at']
                )
                
                return {
                    "type": "memory",
                    "total_keys": total_keys,
                    "active_keys": total_keys - expired_keys,
                    "expired_keys": expired_keys
                }
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {"type": "error", "message": str(e)}
    
    def _calculate_hit_rate(self, redis_info: Dict) -> float:
        """Calcula hit rate do Redis."""
        hits = redis_info.get("keyspace_hits", 0)
        misses = redis_info.get("keyspace_misses", 0)
        total = hits + misses
        
        if total == 0:
            return 0.0
        
        return round((hits / total) * 100, 2)
