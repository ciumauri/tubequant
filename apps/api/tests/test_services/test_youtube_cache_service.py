"""Testes unitários do YouTubeCacheService."""
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import json

import pytest
from sqlalchemy.orm import Session

from app.models.youtube_cache import YouTubeCache
from app.services.youtube_cache_service import YouTubeCacheService


@pytest.fixture
def mock_db():
    """Mock do banco de dados para testes."""
    return Mock(spec=Session)


@pytest.fixture
def cache_service(mock_db):
    """Instância do YouTubeCacheService com mock DB."""
    return YouTubeCacheService(mock_db)


@pytest.fixture
def sample_channel_data():
    """Dados de exemplo de canal do YouTube."""
    return {
        "id": "UCtest123456789",
        "title": "Test Channel",
        "thumbnail_url": "https://example.com/thumb.jpg",
        "custom_url": "testchannel",
        "sub_count": 10000,
        "view_count": 1000000,
        "video_count": 100,
        "description": "Test channel description",
        "published_at": "2020-01-01T00:00:00Z"
    }


class TestYouTubeCacheService:
    """Testes do YouTubeCacheService."""

    def test_get_cached_channel_data_exists(self, cache_service, mock_db, sample_channel_data):
        """Testa busca de dados cacheados quando existem."""
        # Mock do cache existente
        cached_data = YouTubeCache(
            channel_id="UCtest123456789",
            data=json.dumps(sample_channel_data),
            created_at=datetime.utcnow() - timedelta(hours=1)
        )
        
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = cached_data
        
        result = cache_service.get_cached_channel_data("UCtest123456789")
        
        assert result is not None
        assert result["id"] == "UCtest123456789"
        assert result["title"] == "Test Channel"
        assert result["sub_count"] == 10000

    def test_get_cached_channel_data_not_exists(self, cache_service, mock_db):
        """Testa busca de dados cacheados quando não existem."""
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None
        
        result = cache_service.get_cached_channel_data("UCnonexistent")
        
        assert result is None

    def test_cache_channel_data_new(self, cache_service, mock_db, sample_channel_data):
        """Testa cacheamento de novos dados de canal."""
        mock_db.add = Mock()
        mock_db.commit = Mock()
        
        cache_service.cache_channel_data("UCtest123456789", sample_channel_data)
        
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        
        # Verifica se o objeto adicionado tem os dados corretos
        added_object = mock_db.add.call_args[0][0]
        assert added_object.channel_id == "UCtest123456789"
        assert json.loads(added_object.data)["title"] == "Test Channel"

    def test_cache_channel_data_update_existing(self, cache_service, mock_db, sample_channel_data):
        """Testa atualização de dados cacheados existentes."""
        # Mock do cache existente
        existing_cache = YouTubeCache(
            channel_id="UCtest123456789",
            data=json.dumps({"title": "Old Title"}),
            created_at=datetime.utcnow() - timedelta(days=1)
        )
        
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = existing_cache
        
        mock_db.commit = Mock()
        
        cache_service.cache_channel_data("UCtest123456789", sample_channel_data)
        
        # Verifica se os dados foram atualizados
        updated_data = json.loads(existing_cache.data)
        assert updated_data["title"] == "Test Channel"
        mock_db.commit.assert_called_once()

    def test_get_or_fetch_channel_data_from_cache(self, cache_service, sample_channel_data):
        """Testa busca de dados que estão no cache."""
        # Mock do cache existente
        cached_data = YouTubeCache(
            channel_id="UCtest123456789",
            data=json.dumps(sample_channel_data),
            created_at=datetime.utcnow() - timedelta(hours=1)
        )
        
        with patch.object(cache_service, 'get_cached_channel_data') as mock_get:
            with patch.object(cache_service, 'cache_channel_data') as mock_cache:
                mock_get.return_value = sample_channel_data
                
                result = cache_service.get_or_fetch_channel_data("UCtest123456789")
                
                assert result == sample_channel_data
                mock_get.assert_called_once_with("UCtest123456789")
                mock_cache.assert_not_called()

    def test_get_or_fetch_channel_data_from_api(self, cache_service, sample_channel_data):
        """Testa busca de dados da API quando não estão no cache."""
        with patch.object(cache_service, 'get_cached_channel_data') as mock_get:
            with patch.object(cache_service, 'cache_channel_data') as mock_cache:
                with patch('app.services.youtube_cache_service.fetch_channel_details') as mock_fetch:
                    mock_get.return_value = None
                    mock_fetch.return_value = sample_channel_data
                    
                    result = cache_service.get_or_fetch_channel_data("UCtest123456789")
                    
                    assert result == sample_channel_data
                    mock_get.assert_called_once_with("UCtest123456789")
                    mock_fetch.assert_called_once_with("UCtest123456789")
                    mock_cache.assert_called_once_with("UCtest123456789", sample_channel_data)

    def test_cleanup_old_cache(self, cache_service, mock_db):
        """Testa limpeza de cache antigo."""
        # Mock dos caches antigos
        old_cache1 = YouTubeCache(
            channel_id="UCold1",
            data="{}",
            created_at=datetime.utcnow() - timedelta(days=8)
        )
        old_cache2 = YouTubeCache(
            channel_id="UCold2",
            data="{}",
            created_at=datetime.utcnow() - timedelta(days=10)
        )
        
        # Mock do cache recente (não deve ser removido)
        recent_cache = YouTubeCache(
            channel_id="UCrecent",
            data="{}",
            created_at=datetime.utcnow() - timedelta(days=1)
        )
        
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [old_cache1, old_cache2, recent_cache]
        
        mock_db.delete = Mock()
        mock_db.commit = Mock()
        
        deleted_count = cache_service.cleanup_old_cache(days=7)
        
        # Deve remover apenas os caches antigos
        assert deleted_count == 2
        assert mock_db.delete.call_count == 2
        mock_db.commit.assert_called_once()

    def test_get_cache_stats(self, cache_service, mock_db):
        """Testa obtenção de estatísticas do cache."""
        # Mock das estatísticas
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.count.return_value = 150
        
        stats = cache_service.get_cache_stats()
        
        assert stats["total_cached_channels"] == 150
        assert "cache_hit_rate" in stats
        assert "oldest_cache" in stats
        assert "newest_cache" in stats

    def test_is_cache_valid_fresh(self, cache_service):
        """Testa validação de cache fresco."""
        fresh_cache = YouTubeCache(
            channel_id="UCfresh",
            data="{}",
            created_at=datetime.utcnow() - timedelta(hours=1)
        )
        
        assert cache_service._is_cache_valid(fresh_cache, hours=24) is True

    def test_is_cache_valid_expired(self, cache_service):
        """Testa validação de cache expirado."""
        expired_cache = YouTubeCache(
            channel_id="UCexpired",
            data="{}",
            created_at=datetime.utcnow() - timedelta(hours=25)
        )
        
        assert cache_service._is_cache_valid(expired_cache, hours=24) is False

    def test_update_channel_from_cache_success(self, cache_service, mock_db):
        """Testa atualização de canal a partir do cache com sucesso."""
        # Mock do canal existente
        channel = Mock()
        channel.title = None
        channel.sub_count = None
        
        # Mock do cache
        cached_data = {
            "title": "Cached Title",
            "sub_count": 5000,
            "view_count": 500000,
            "video_count": 50
        }
        cache_entry = YouTubeCache(
            channel_id="UCtest123",
            data=json.dumps(cached_data),
            created_at=datetime.utcnow() - timedelta(hours=1)
        )
        
        with patch.object(cache_service, 'get_cached_channel_data') as mock_get:
            mock_get.return_value = cached_data
            
            result = cache_service.update_channel_from_cache(channel, "UCtest123")
            
            assert result is True
            assert channel.title == "Cached Title"
            assert channel.sub_count == 5000

    def test_update_channel_from_cache_no_data(self, cache_service):
        """Testa atualização de canal quando não há dados no cache."""
        channel = Mock()
        
        with patch.object(cache_service, 'get_cached_channel_data') as mock_get:
            mock_get.return_value = None
            
            result = cache_service.update_channel_from_cache(channel, "UCtest123")
            
            assert result is False
