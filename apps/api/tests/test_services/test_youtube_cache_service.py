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
        """Testa busca de dados cacheados quando existem (serviço usa SQL raw + execute)."""
        # Serviço usa db.execute(text(...), params).fetchone(); result[0] = coluna data (JSON)
        mock_db.execute.return_value.fetchone.return_value = (
            json.dumps(sample_channel_data),
            datetime.utcnow() - timedelta(hours=1),
        )
        
        result = cache_service.get_cached_channel_data("UCtest123456789")
        
        assert result is not None
        assert result["id"] == "UCtest123456789"
        assert result["title"] == "Test Channel"
        assert result["sub_count"] == 10000

    def test_get_cached_channel_data_not_exists(self, cache_service, mock_db):
        """Testa busca de dados cacheados quando não existem."""
        mock_db.execute.return_value.fetchone.return_value = None
        
        result = cache_service.get_cached_channel_data("UCnonexistent")
        
        assert result is None

    def test_cache_channel_data_new(self, cache_service, mock_db, sample_channel_data):
        """Testa cacheamento de novos dados de canal (serviço usa INSERT via execute)."""
        with patch.object(cache_service, "get_cached_channel_data", return_value=None):
            mock_db.commit = Mock()
            cache_service.cache_channel_data("UCtest123456789", sample_channel_data)
            mock_db.execute.assert_called()
            mock_db.commit.assert_called_once()

    def test_cache_channel_data_update_existing(self, cache_service, mock_db, sample_channel_data):
        """Testa atualização de dados cacheados existentes (UPDATE via execute)."""
        with patch.object(cache_service, "get_cached_channel_data", return_value={"title": "Old"}):
            mock_db.commit = Mock()
            cache_service.cache_channel_data("UCtest123456789", sample_channel_data)
            mock_db.execute.assert_called()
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
                # Patch no módulo onde é usado, não onde é importado
                with patch('app.services.youtube_cache_service.get_channel_details') as mock_fetch:
                    mock_get.return_value = None
                    mock_fetch.return_value = sample_channel_data
                    
                    result = cache_service.get_or_fetch_channel_data("UCtest123456789")
                    
                    assert result == sample_channel_data
                    mock_get.assert_called_once_with("UCtest123456789")
                    mock_fetch.assert_called_once_with("UCtest123456789")
                    mock_cache.assert_called_once_with("UCtest123456789", sample_channel_data)

    def test_cleanup_old_cache(self, cache_service, mock_db):
        """Testa limpeza de cache antigo (serviço usa DELETE via execute; parâmetro é max_age_days)."""
        mock_result = Mock()
        mock_result.rowcount = 2
        mock_db.execute.return_value = mock_result
        mock_db.commit = Mock()
        
        deleted_count = cache_service.cleanup_old_cache(max_age_days=7)
        
        assert deleted_count == 2
        mock_db.execute.assert_called_once()
        mock_db.commit.assert_called_once()

    def test_get_cache_stats(self, cache_service, mock_db):
        """Testa obtenção de estatísticas do cache (total_entries, recent_entries, etc.)."""
        from datetime import datetime as dt
        now = dt.utcnow()
        mock_db.execute.return_value.fetchone.return_value = (150, 100, 50, now, now)
        
        stats = cache_service.get_cache_stats()
        
        assert stats["total_entries"] == 150
        assert "recent_entries" in stats
        assert "old_entries" in stats
        assert "oldest_entry" in stats
        assert "newest_entry" in stats

    def test_update_channel_from_cache_success(self, cache_service, mock_db):
        """Testa atualização de canal a partir do cache (update_channel_from_cache(channel_id) só recebe channel_id)."""
        channel = Mock()
        channel.title = None
        channel.sub_count = None
        channel.thumbnail_url = None
        channel.custom_url = None
        channel.view_count = None
        channel.video_count = None
        channel.last_updated = None
        cached_data = {
            "title": "Cached Title",
            "sub_count": 5000,
            "view_count": 500000,
            "video_count": 50,
            "thumbnail_url": "",
            "custom_url": "",
        }
        mock_db.query.return_value.filter.return_value.first.return_value = channel
        
        with patch.object(cache_service, "get_or_fetch_channel_data", return_value=cached_data):
            result = cache_service.update_channel_from_cache("UCtest123")
            
            assert result is channel
            assert channel.title == "Cached Title"
            assert channel.sub_count == 5000

    def test_update_channel_from_cache_no_data(self, cache_service):
        """Testa atualização de canal quando não há dados no cache."""
        with patch.object(cache_service, "get_or_fetch_channel_data", return_value=None):
            result = cache_service.update_channel_from_cache("UCtest123")
            assert result is None
