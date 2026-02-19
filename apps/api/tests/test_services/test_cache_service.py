"""Testes para CacheService."""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import json

from app.services.cache_service import CacheService, StarterCacheService


class TestCacheService:
    """Testes para CacheService."""
    
    def test_get_with_redis(self):
        """Testa obtenção de valor do cache com Redis."""
        mock_redis = MagicMock()
        mock_redis.get.return_value = json.dumps({"key": "value"}).encode()
        
        service = CacheService(redis_client=mock_redis)
        result = service.get("test_key")
        
        assert result == {"key": "value"}
        mock_redis.get.assert_called_once_with("test_key")
    
    def test_get_with_memory_cache(self):
        """Testa obtenção de valor do cache em memória."""
        service = CacheService(redis_client=None)
        service.memory_cache["test_key"] = {
            "value": {"data": "test"},
            "expires_at": datetime.utcnow() + timedelta(seconds=3600)
        }
        
        result = service.get("test_key")
        
        assert result == {"data": "test"}
    
    def test_get_expired_memory_cache(self):
        """Testa obtenção de valor expirado em memória."""
        service = CacheService(redis_client=None)
        service.memory_cache["expired_key"] = {
            "value": {"data": "test"},
            "expires_at": datetime.utcnow() - timedelta(seconds=1)
        }
        
        result = service.get("expired_key")
        
        assert result is None
        assert "expired_key" not in service.memory_cache
    
    def test_set_with_redis(self):
        """Testa definição de valor no cache com Redis."""
        mock_redis = MagicMock()
        service = CacheService(redis_client=mock_redis)
        
        result = service.set("test_key", {"data": "value"}, ttl=3600)
        
        assert result is True
        mock_redis.setex.assert_called_once()
    
    def test_set_with_memory_cache(self):
        """Testa definição de valor no cache em memória."""
        service = CacheService(redis_client=None)
        
        result = service.set("test_key", {"data": "value"}, ttl=3600)
        
        assert result is True
        assert "test_key" in service.memory_cache
    
    def test_delete_with_redis(self):
        """Testa exclusão de chave do cache com Redis."""
        mock_redis = MagicMock()
        service = CacheService(redis_client=mock_redis)
        
        result = service.delete("test_key")
        
        assert result is True
        mock_redis.delete.assert_called_once_with("test_key")
    
    def test_delete_with_memory_cache(self):
        """Testa exclusão de chave do cache em memória."""
        service = CacheService(redis_client=None)
        service.memory_cache["test_key"] = {
            "value": {"data": "test"},
            "expires_at": datetime.utcnow() + timedelta(seconds=3600)
        }
        
        result = service.delete("test_key")
        
        assert result is True
        assert "test_key" not in service.memory_cache
    
    def test_clear_pattern_with_redis(self):
        """Testa exclusão por padrão com Redis."""
        mock_redis = MagicMock()
        mock_redis.keys.return_value = [b"key:1", b"key:2"]
        mock_redis.delete.return_value = 2
        
        service = CacheService(redis_client=mock_redis)
        result = service.clear_pattern("key")
        
        assert result == 2
        mock_redis.keys.assert_called_once()
    
    def test_clear_pattern_with_memory_cache(self):
        """Testa exclusão por padrão em memória."""
        service = CacheService(redis_client=None)
        service.memory_cache["key:1"] = {"value": {}, "expires_at": datetime.utcnow() + timedelta(seconds=3600)}
        service.memory_cache["key:2"] = {"value": {}, "expires_at": datetime.utcnow() + timedelta(seconds=3600)}
        service.memory_cache["other"] = {"value": {}, "expires_at": datetime.utcnow() + timedelta(seconds=3600)}
        
        result = service.clear_pattern("key")
        
        assert result == 2
        assert "other" in service.memory_cache
    
    def test_get_ttl_with_redis(self):
        """Testa obtenção de TTL com Redis."""
        mock_redis = MagicMock()
        mock_redis.ttl.return_value = 3600
        
        service = CacheService(redis_client=mock_redis)
        result = service.get_ttl("test_key")
        
        assert result == 3600
        mock_redis.ttl.assert_called_once_with("test_key")
    
    def test_get_ttl_with_memory_cache(self):
        """Testa obtenção de TTL em memória."""
        service = CacheService(redis_client=None)
        expires_at = datetime.utcnow() + timedelta(seconds=3600)
        service.memory_cache["test_key"] = {
            "value": {"data": "test"},
            "expires_at": expires_at
        }
        
        result = service.get_ttl("test_key")
        
        assert result is not None
        assert result > 0
    
    def test_generate_key(self):
        """Testa geração de chave de cache."""
        service = CacheService()
        
        key1 = service._generate_key("prefix", param1="value1", param2="value2")
        key2 = service._generate_key("prefix", param2="value2", param1="value1")
        
        # Deve gerar a mesma chave independente da ordem dos parâmetros
        assert key1 == key2


class TestStarterCacheService:
    """Testes para StarterCacheService."""
    
    @pytest.fixture
    def cache_service(self):
        """Instância do CacheService."""
        return CacheService(redis_client=None)
    
    @pytest.fixture
    def starter_cache(self, cache_service):
        """Instância do StarterCacheService."""
        return StarterCacheService(cache_service)
    
    def test_get_niches_ranking(self, starter_cache, cache_service):
        """Testa obtenção de ranking de nichos."""
        cache_service.set("test_key", [{"niche": "Tech"}], ttl=3600)
        
        # Mock da geração de chave
        with patch.object(cache_service, '_generate_key', return_value="test_key"):
            result = starter_cache.get_niches_ranking("BR", limit=20)
            
            assert result is not None
    
    def test_set_niches_ranking(self, starter_cache, cache_service):
        """Testa definição de ranking de nichos."""
        niches = [{"niche": "Tech", "score": 85.0}]
        
        with patch.object(cache_service, '_generate_key', return_value="test_key"):
            result = starter_cache.set_niches_ranking("BR", niches, ttl=21600)
            
            assert result is True
    
    def test_get_recommendations(self, starter_cache, cache_service):
        """Testa obtenção de recomendações."""
        recommendations = {"niches": [], "subniches": []}
        cache_service.set("test_key", recommendations, ttl=3600)
        
        with patch.object(cache_service, '_generate_key', return_value="test_key"):
            result = starter_cache.get_recommendations("income", "BR", time_hours=24)
            
            assert result is not None
    
    def test_set_recommendations(self, starter_cache, cache_service):
        """Testa definição de recomendações."""
        recommendations = {"niches": [], "subniches": []}
        
        with patch.object(cache_service, '_generate_key', return_value="test_key"):
            result = starter_cache.set_recommendations("income", "BR", 24, recommendations, ttl=3600)
            
            assert result is True
    
    def test_invalidate_niche_cache(self, starter_cache, cache_service):
        """Testa invalidação de cache de niche."""
        cache_service.memory_cache["niches_ranking:1"] = {
            "value": {},
            "expires_at": datetime.utcnow() + timedelta(seconds=3600)
        }
        
        result = starter_cache.invalidate_niche_cache(niche_id=1)
        
        assert result >= 0
    
    def test_invalidate_recommendations_cache(self, starter_cache, cache_service):
        """Testa invalidação de cache de recomendações."""
        cache_service.memory_cache["recommendations:income"] = {
            "value": {},
            "expires_at": datetime.utcnow() + timedelta(seconds=3600)
        }
        
        result = starter_cache.invalidate_recommendations_cache()
        
        assert result >= 0
    
    def test_get_cache_stats_memory(self, starter_cache, cache_service):
        """Testa obtenção de estatísticas do cache em memória."""
        cache_service.memory_cache["key1"] = {
            "value": {},
            "expires_at": datetime.utcnow() + timedelta(seconds=3600)
        }
        
        stats = starter_cache.get_cache_stats()
        
        assert "type" in stats
        assert stats["type"] == "memory"
    
    def test_get_cache_stats_redis(self, starter_cache):
        """Testa obtenção de estatísticas do cache Redis."""
        mock_redis = MagicMock()
        mock_redis.info.return_value = {
            "keyspace_hits": 100,
            "keyspace_misses": 50,
            "connected_clients": 5,
            "used_memory_human": "1MB"
        }
        
        cache_service = CacheService(redis_client=mock_redis)
        starter_cache = StarterCacheService(cache_service)
        
        stats = starter_cache.get_cache_stats()
        
        assert "type" in stats
        assert stats["type"] == "redis"
        assert "hit_rate" in stats
