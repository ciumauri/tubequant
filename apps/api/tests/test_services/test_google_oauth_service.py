"""Testes para GoogleOAuthService."""
import pytest
from unittest.mock import Mock, patch, MagicMock
import httpx

from app.services.google_oauth_service import GoogleOAuthService, get_oauth_service


class TestGoogleOAuthService:
    """Testes para GoogleOAuthService."""
    
    @patch('app.services.google_oauth_service.settings')
    def test_get_authorization_url_success(self, mock_settings):
        """Testa obtenção de URL de autorização."""
        mock_settings.google_oauth_client_id = "test_client_id"
        mock_settings.google_oauth_redirect_uri = "http://localhost:3000/callback"
        
        service = GoogleOAuthService()
        url = service.get_authorization_url("test_state")
        
        assert "accounts.google.com" in url
        assert "test_state" in url
        assert "test_client_id" in url
    
    @patch('app.services.google_oauth_service.settings')
    @patch('app.services.google_oauth_service.httpx.Client')
    def test_exchange_code_for_tokens_success(self, mock_client_class, mock_settings):
        """Testa troca de código por tokens."""
        mock_settings.google_oauth_client_id = "test_client_id"
        mock_settings.google_oauth_client_secret = "test_secret"
        mock_settings.google_oauth_redirect_uri = "http://localhost:3000/callback"
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "test_access_token",
            "refresh_token": "test_refresh_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_client.__enter__.return_value = mock_client
        mock_client.__exit__.return_value = None
        mock_client_class.return_value = mock_client
        
        service = GoogleOAuthService()
        tokens = service.exchange_code_for_tokens("test_code")
        
        assert "access_token" in tokens
        assert tokens["access_token"] == "test_access_token"
    
    @patch('app.services.google_oauth_service.settings')
    @patch('app.services.google_oauth_service.httpx.Client')
    def test_get_user_info_success(self, mock_client_class, mock_settings):
        """Testa obtenção de informações do usuário."""
        mock_settings.google_oauth_client_id = "test_client_id"
        mock_settings.google_oauth_client_secret = "test_secret"
        mock_settings.google_oauth_redirect_uri = "http://localhost:3000/callback"
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "email": "test@example.com",
            "name": "Test User",
            "picture": "http://example.com/pic.jpg"
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = MagicMock()
        mock_client.get.return_value = mock_response
        mock_client.__enter__.return_value = mock_client
        mock_client.__exit__.return_value = None
        mock_client_class.return_value = mock_client
        
        service = GoogleOAuthService()
        user_info = service.get_user_info("test_token")
        
        assert "email" in user_info
        assert user_info["email"] == "test@example.com"
    
    @patch('app.services.google_oauth_service.settings')
    @patch('app.services.google_oauth_service.httpx.Client')
    def test_refresh_access_token_success(self, mock_client_class, mock_settings):
        """Testa renovação de access token."""
        mock_settings.google_oauth_client_id = "test_client_id"
        mock_settings.google_oauth_client_secret = "test_secret"
        mock_settings.google_oauth_redirect_uri = "http://localhost:3000/callback"
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "new_access_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = MagicMock()
        mock_client.post.return_value = mock_response
        mock_client.__enter__.return_value = mock_client
        mock_client.__exit__.return_value = None
        mock_client_class.return_value = mock_client
        
        service = GoogleOAuthService()
        tokens = service.refresh_access_token("test_refresh_token")
        
        assert "access_token" in tokens
        assert tokens["access_token"] == "new_access_token"
    
    def test_get_oauth_service_singleton(self):
        """Testa que get_oauth_service retorna instância singleton."""
        # Resetar o singleton
        import app.services.google_oauth_service
        app.services.google_oauth_service._oauth_service = None
        
        service1 = get_oauth_service()
        service2 = get_oauth_service()
        
        # Deve ser a mesma instância (singleton)
        assert service1 is service2
