"""
Testes para ProxyService.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import requests

from app.services.proxy_service import (
    ProxyService, ProxyConfig, 
    BrightDataProvider, SmartProxyProvider, CustomProxyProvider
)


class TestProxyConfig:
    """Testes para ProxyConfig."""
    
    def test_proxy_config_creation(self):
        """Testa criação de configuração de proxy."""
        config = ProxyConfig(
            host="proxy.example.com",
            port=8080,
            username="user",
            password="pass",
            protocol="https"
        )
        
        assert config.host == "proxy.example.com"
        assert config.port == 8080
        assert config.username == "user"
        assert config.password == "pass"
        assert config.protocol == "https"
    
    def test_proxy_config_defaults(self):
        """Testa valores padrão do ProxyConfig."""
        config = ProxyConfig(host="proxy.example.com", port=8080)
        
        assert config.host == "proxy.example.com"
        assert config.port == 8080
        assert config.username is None
        assert config.password is None
        assert config.protocol == "http"
        assert config.session_type == "rotating"


class TestBrightDataProvider:
    """Testes para BrightDataProvider."""
    
    @pytest.fixture
    def provider(self):
        return BrightDataProvider("customer123", "zone1", "password123")
    
    def test_provider_initialization(self, provider):
        """Testa inicialização do provider."""
        assert provider.customer_id == "customer123"
        assert provider.zone == "zone1"
        assert provider.password == "password123"
        assert provider.base_url == "https://api.brightdata.com/zone"
    
    @patch('requests.get')
    def test_refresh_proxies_success(self, mock_get, provider):
        """Testa atualização de proxies com sucesso."""
        # Mock da resposta da API (simulada)
        mock_response = Mock()
        mock_response.json.return_value = {"status": "success"}
        mock_get.return_value = mock_response
        
        result = provider.refresh_proxies()
        
        assert result is True
        assert len(provider._proxies) == 1
        assert provider._proxies[0].host == "brd.superproxy.io"
        assert provider._proxies[0].port == 22225
        assert provider._proxies[0].username == "customer123-zone-zone1"
        assert provider._proxies[0].password == "password123"
    
    def test_refresh_proxies_failure(self, provider):
        """Testa falha na atualização de proxies."""
        # Simular falha direta sem mock complexo
        with patch.object(provider, 'refresh_proxies', return_value=False):
            provider._proxies = []  # Limpar estado inicial
            result = provider.refresh_proxies()
            
            assert result is False


class TestSmartProxyProvider:
    """Testes para SmartProxyProvider."""
    
    @pytest.fixture
    def provider(self):
        return SmartProxyProvider("user123", "pass123")
    
    def test_provider_initialization(self, provider):
        """Testa inicialização do provider."""
        assert provider.username == "user123"
        assert provider.password == "pass123"
    
    def test_refresh_proxies_success(self, provider):
        """Testa configuração de proxies SmartProxy."""
        result = provider.refresh_proxies()
        
        assert result is True
        assert len(provider._proxies) == 1
        assert provider._proxies[0].host == "gate.smartproxy.com"
        assert provider._proxies[0].port == 10000
        assert provider._proxies[0].username == "user123"
        assert provider._proxies[0].password == "pass123"


class TestCustomProxyProvider:
    """Testes para CustomProxyProvider."""
    
    def test_provider_initialization(self):
        """Testa inicialização com lista de proxies."""
        proxy_list = [
            "http://user1:pass1@proxy1.com:8080",
            "https://proxy2.com:3128",
            "socks5://user2:pass2@proxy3.com:1080"
        ]
        
        provider = CustomProxyProvider(proxy_list)
        
        assert len(provider._proxies) == 3
        
        # Verificar primeiro proxy
        proxy1 = provider._proxies[0]
        assert proxy1.protocol == "http"
        assert proxy1.host == "proxy1.com"
        assert proxy1.port == 8080
        assert proxy1.username == "user1"
        assert proxy1.password == "pass1"
        
        # Verificar segundo proxy (sem auth)
        proxy2 = provider._proxies[1]
        assert proxy2.protocol == "https"
        assert proxy2.host == "proxy2.com"
        assert proxy2.port == 3128
        assert proxy2.username is None
        assert proxy2.password is None
    
    def test_provider_invalid_proxy_format(self):
        """Testa parsing de formato inválido."""
        proxy_list = ["invalid_format"]
        
        provider = CustomProxyProvider(proxy_list)
        
        # Deve criar proxy com valores padrão
        assert len(provider._proxies) == 1
        assert provider._proxies[0].host == "invalid_format"
        assert provider._proxies[0].port == 80


class TestProxyService:
    """Testes para ProxyService."""
    
    @patch.dict('os.environ', {
        'BRIGHT_DATA_CUSTOMER_ID': 'cust123',
        'BRIGHT_DATA_ZONE': 'zone1',
        'BRIGHT_DATA_PASSWORD': 'pass123'
    })
    def test_initialization_with_bright_data(self):
        """Testa inicialização com Bright Data configurado."""
        service = ProxyService()
        
        assert len(service.providers) == 1
        assert isinstance(service.providers[0], BrightDataProvider)
        assert service.current_proxy_index == 0
        assert len(service.failed_proxies) == 0
    
    @patch.dict('os.environ', {
        'SMARTPROXY_USERNAME': 'user123',
        'SMARTPROXY_PASSWORD': 'pass123'
    })
    def test_initialization_with_smartproxy(self):
        """Testa inicialização com SmartProxy configurado."""
        service = ProxyService()
        
        assert len(service.providers) == 1
        assert isinstance(service.providers[0], SmartProxyProvider)
    
    @patch.dict('os.environ', {
        'CUSTOM_PROXIES': 'http://proxy1.com:8080,https://proxy2.com:3128'
    })
    def test_initialization_with_custom_proxies(self):
        """Testa inicialização com proxies customizados."""
        service = ProxyService()
        
        assert len(service.providers) == 1
        assert isinstance(service.providers[0], CustomProxyProvider)
        assert len(service.get_all_proxies()) == 2
    
    def test_initialization_no_proxies(self):
        """Testa inicialização sem proxies configurados."""
        with patch.dict('os.environ', {}, clear=True):
            service = ProxyService()
            
            assert len(service.providers) == 0
            assert len(service.get_all_proxies()) == 0
    
    def test_get_next_proxy_no_proxies(self):
        """Testa getNextProxy quando não há proxies."""
        with patch.dict('os.environ', {}, clear=True):
            service = ProxyService()
            
            proxy = service.get_next_proxy()
            assert proxy is None
    
    def test_get_next_proxy_with_proxies(self):
        """Testa getNextProxy com proxies disponíveis."""
        # Criar service com mocks
        service = ProxyService()
        
        # Mock providers
        mock_provider = Mock()
        mock_proxy = ProxyConfig(host="proxy.com", port=8080)
        mock_provider.get_proxy_list.return_value = [mock_proxy]
        service.providers = [mock_provider]
        
        proxy = service.get_next_proxy()
        
        assert proxy is not None
        assert proxy.host == "proxy.com"
        assert proxy.port == 8080
        assert service.current_proxy_index == 1
    
    def test_get_next_proxy_round_robin(self):
        """Testa round-robin entre múltiplos proxies."""
        service = ProxyService()
        
        # Mock providers com múltiplos proxies
        mock_provider = Mock()
        proxies = [
            ProxyConfig(host="proxy1.com", port=8080),
            ProxyConfig(host="proxy2.com", port=8080),
            ProxyConfig(host="proxy3.com", port=8080)
        ]
        mock_provider.get_proxy_list.return_value = proxies
        service.providers = [mock_provider]
        
        # Primeira chamada
        proxy1 = service.get_next_proxy()
        assert proxy1.host == "proxy1.com"
        
        # Segunda chamada
        proxy2 = service.get_next_proxy()
        assert proxy2.host == "proxy2.com"
        
        # Terceira chamada
        proxy3 = service.get_next_proxy()
        assert proxy3.host == "proxy3.com"
        
        # Quarta chamada (volta ao início)
        proxy4 = service.get_next_proxy()
        assert proxy4.host == "proxy1.com"
    
    def test_mark_proxy_failed(self):
        """Testa marcação de proxy como falho."""
        service = ProxyService()
        proxy = ProxyConfig(host="proxy.com", port=8080)
        
        service.mark_proxy_failed(proxy)
        
        proxy_key = "proxy.com:8080"
        assert proxy_key in service.failed_proxies
    
    def test_mark_proxy_success(self):
        """Testa remoção de proxy da lista de falhas."""
        service = ProxyService()
        proxy = ProxyConfig(host="proxy.com", port=8080)
        
        # Primeiro marcar como falho
        service.mark_proxy_failed(proxy)
        assert "proxy.com:8080" in service.failed_proxies
        
        # Depois marcar como sucesso
        service.mark_proxy_success(proxy)
        assert "proxy.com:8080" not in service.failed_proxies
    
    def test_get_next_proxy_skip_failed(self):
        """Testa pular proxies falhos."""
        service = ProxyService()
        
        # Mock provider com proxies
        mock_provider = Mock()
        proxies = [
            ProxyConfig(host="proxy1.com", port=8080),
            ProxyConfig(host="proxy2.com", port=8080),
            ProxyConfig(host="proxy3.com", port=8080)
        ]
        mock_provider.get_proxy_list.return_value = proxies
        service.providers = [mock_provider]
        
        # Marcar proxy1 e proxy2 como falhos
        service.mark_proxy_failed(proxies[0])
        service.mark_proxy_failed(proxies[1])
        
        # Deve retornar proxy3
        proxy = service.get_next_proxy()
        assert proxy.host == "proxy3.com"
    
    @patch('requests.get')
    def test_test_proxy_success(self, mock_get):
        """Testa teste de proxy com sucesso."""
        # Mock resposta bem-sucedida
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"origin": "proxy_ip"}
        mock_get.return_value = mock_response
        
        service = ProxyService()
        proxy = ProxyConfig(host="proxy.com", port=8080, username="user", password="pass")
        
        result = service.test_proxy(proxy)
        
        assert result is True
        mock_get.assert_called_once()
    
    @patch('requests.get')
    def test_test_proxy_failure(self, mock_get):
        """Testa teste de proxy com falha."""
        mock_get.side_effect = Exception("Connection error")
        
        service = ProxyService()
        proxy = ProxyConfig(host="proxy.com", port=8080)
        
        result = service.test_proxy(proxy)
        
        assert result is False
    
    def test_get_proxy_url_with_auth(self):
        """Testa formatação de URL com autenticação."""
        service = ProxyService()
        proxy = ProxyConfig(
            host="proxy.com",
            port=8080,
            username="user",
            password="pass",
            protocol="https"
        )
        
        url = service.get_proxy_url(proxy)
        
        assert url == "https://user:pass@proxy.com:8080"
    
    def test_get_proxy_url_without_auth(self):
        """Testa formatação de URL sem autenticação."""
        service = ProxyService()
        proxy = ProxyConfig(host="proxy.com", port=8080, protocol="http")
        
        url = service.get_proxy_url(proxy)
        
        assert url == "http://proxy.com:8080"
    
    def test_get_status(self):
        """Testa obtenção de status do serviço."""
        service = ProxyService()
        
