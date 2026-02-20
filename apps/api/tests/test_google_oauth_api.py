"""Testes para endpoints de Google OAuth."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta, timezone
import uuid

from app.main import app
from app.core.database import get_db
from app.models.user import User, UserRole


@pytest.fixture
def client():
    """Cliente de teste FastAPI."""
    # Override do get_db para retornar um mock
    mock_db = Mock()
    app.dependency_overrides[get_db] = lambda: mock_db
    
    yield TestClient(app)
    
    # Limpar override após o teste
    app.dependency_overrides.clear()


class TestGoogleOAuth:
    """Testes para endpoints de Google OAuth."""
    
    @patch('app.api.google_oauth.get_oauth_service')
    def test_get_authorization_url_success(self, mock_get_service, client):
        """Testa obtenção de URL de autorização."""
        mock_service = Mock()
        mock_service.get_authorization_url.return_value = "https://accounts.google.com/authorize?..."
        mock_get_service.return_value = mock_service
        
        response = client.get("/api/auth/google/authorization-url")
        
        assert response.status_code == 200
        data = response.json()
        assert "authorization_url" in data
        assert "state" in data
    
    @patch('app.api.google_oauth.get_oauth_service')
    @patch('app.api.google_oauth.create_access_token')
    def test_handle_callback_success_existing_user(self, mock_create_token, mock_get_service, client):
        """Testa callback com usuário existente."""
        from app.models.user import UserRole
        
        # Mock do banco de dados
        mock_db = Mock()
        mock_user = User(
            id=uuid.uuid4(),
            email="test@example.com",
            role=UserRole.USER
        )
        mock_db.query.return_value.filter_by.return_value.first.return_value = mock_user
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        
        # Mock do serviço OAuth
        mock_service = Mock()
        mock_service.exchange_code_for_tokens.return_value = {
            "access_token": "test_access_token",
            "refresh_token": "test_refresh_token",
            "expires_in": 3600
        }
        mock_service.get_user_info.return_value = {
            "email": "test@example.com"
        }
        mock_get_service.return_value = mock_service
        
        mock_create_token.return_value = "app_access_token"
        
        response = client.post("/api/auth/google/callback?code=test_code")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "access_token" in data
        assert "user" in data
        
        app.dependency_overrides.clear()
    
    @patch('app.api.google_oauth.get_oauth_service')
    @patch('app.api.google_oauth.create_access_token')
    def test_handle_callback_success_new_user(self, mock_create_token, mock_get_service, client):
        """Testa callback criando novo usuário."""
        from app.models.user import UserRole
        
        # Mock do banco de dados
        mock_db = Mock()
        mock_db.query.return_value.filter_by.return_value.first.return_value = None
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        
        # Mock do serviço OAuth
        mock_service = Mock()
        mock_service.exchange_code_for_tokens.return_value = {
            "access_token": "test_access_token",
            "refresh_token": "test_refresh_token",
            "expires_in": 3600
        }
        mock_service.get_user_info.return_value = {
            "email": "newuser@example.com"
        }
        mock_get_service.return_value = mock_service
        
        mock_create_token.return_value = "app_access_token"
        
        response = client.post("/api/auth/google/callback?code=test_code")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        # Verificar que usuário foi criado
        assert mock_db.add.called
        
        app.dependency_overrides.clear()
    
    @patch('app.api.google_oauth.get_oauth_service')
    def test_handle_callback_no_access_token(self, mock_get_service, client):
        """Testa callback sem access token."""
        mock_service = Mock()
        mock_service.exchange_code_for_tokens.return_value = {}
        mock_get_service.return_value = mock_service
        
        response = client.post("/api/auth/google/callback?code=test_code")
        
        assert response.status_code == 400
        assert "access token" in response.json()["detail"].lower()
    
    @patch('app.api.google_oauth.get_oauth_service')
    def test_handle_callback_no_email(self, mock_get_service, client):
        """Testa callback sem email."""
        mock_service = Mock()
        mock_service.exchange_code_for_tokens.return_value = {
            "access_token": "test_token"
        }
        mock_service.get_user_info.return_value = {}
        mock_get_service.return_value = mock_service
        
        response = client.post("/api/auth/google/callback?code=test_code")
        
        assert response.status_code == 400
        assert "email" in response.json()["detail"].lower()
    
    @patch('app.api.google_oauth.get_oauth_service')
    def test_handle_callback_error(self, mock_get_service, client):
        """Testa tratamento de erro no callback."""
        mock_service = Mock()
        mock_service.exchange_code_for_tokens.side_effect = Exception("OAuth error")
        mock_get_service.return_value = mock_service
        
        response = client.post("/api/auth/google/callback?code=test_code")
        
        assert response.status_code == 500
