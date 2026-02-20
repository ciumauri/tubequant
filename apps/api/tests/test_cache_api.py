"""Testes para endpoints de cache."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import uuid

from app.main import app
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User


@pytest.fixture
def client():
    """Cliente de teste FastAPI."""
    from app.models.user import UserRole
    import uuid
    mock_user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        role=UserRole.USER
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    
    # Override do get_db para retornar um mock
    mock_db = Mock()
    app.dependency_overrides[get_db] = lambda: mock_db
    
    yield TestClient(app)
    
    # Limpar override após o teste
    app.dependency_overrides.clear()


class TestCacheStats:
    """Testes para endpoint de estatísticas de cache."""
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_get_cache_stats_success(self, mock_service_class, client):
        """Testa obtenção de estatísticas de cache."""
        mock_service = Mock()
        mock_service.get_cache_stats.return_value = {
            "total_entries": 100,
            "oldest_entry": "2024-01-01",
            "newest_entry": "2024-01-31"
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/cache/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "data" in data
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_get_cache_stats_error(self, mock_service_class, client):
        """Testa tratamento de erro nas estatísticas."""
        mock_service = Mock()
        mock_service.get_cache_stats.side_effect = Exception("Database error")
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/cache/stats")
        
        assert response.status_code == 500


class TestCacheCleanup:
    """Testes para endpoint de limpeza de cache."""
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_cleanup_cache_success(self, mock_service_class, client):
        """Testa limpeza de cache."""
        mock_service = Mock()
        mock_service.cleanup_old_cache.return_value = 50
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/cache/cleanup?max_age_days=30")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "deleted_count" in data
        assert data["deleted_count"] == 50
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_cleanup_cache_error(self, mock_service_class, client):
        """Testa tratamento de erro na limpeza."""
        mock_service = Mock()
        mock_service.cleanup_old_cache.side_effect = Exception("Database error")
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/cache/cleanup")
        
        assert response.status_code == 500


class TestCacheRefresh:
    """Testes para endpoint de refresh de cache."""
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_refresh_channel_cache_success(self, mock_service_class, client):
        """Testa refresh de cache de canal."""
        mock_service = Mock()
        mock_service.get_or_fetch_channel_data.return_value = {
            "channel_id": "UC123",
            "title": "Test Channel"
        }
        mock_service.update_channel_from_cache.return_value = Mock()
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/cache/refresh/UC123")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["channel_id"] == "UC123"
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_refresh_channel_cache_not_found(self, mock_service_class, client):
        """Testa refresh de cache de canal inexistente."""
        mock_service = Mock()
        mock_service.get_or_fetch_channel_data.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/cache/refresh/UC999")
        
        assert response.status_code == 404
    
    @patch('app.api.cache.YouTubeCacheService')
    def test_refresh_channel_cache_error(self, mock_service_class, client):
        """Testa tratamento de erro no refresh."""
        mock_service = Mock()
        mock_service.get_or_fetch_channel_data.side_effect = Exception("API error")
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/cache/refresh/UC123")
        
        assert response.status_code == 500
