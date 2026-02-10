"""
Serviço de gerenciamento de proxy rotativo.
Suporta múltiplos provedores (Bright Data, SmartProxy, etc.).
"""
import os
import random
import time
import logging
from typing import List, Optional, Dict
from dataclasses import dataclass
from abc import ABC, abstractmethod
import requests

logger = logging.getLogger(__name__)


@dataclass
class ProxyConfig:
    """Configuração de proxy."""
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    protocol: str = "http"
    country: Optional[str] = None
    session_type: str = "rotating"  # rotating, sticky, etc.


class ProxyProvider(ABC):
    """Interface abstrata para provedores de proxy."""
    
    @abstractmethod
    def get_proxy_list(self) -> List[ProxyConfig]:
        """Retorna lista de proxies disponíveis."""
        pass
    
    @abstractmethod
    def refresh_proxies(self) -> bool:
        """Atualiza lista de proxies."""
        pass


class BrightDataProvider(ProxyProvider):
    """Integração com Bright Data."""
    
    def __init__(self, customer_id: str, zone: str, password: str):
        self.customer_id = customer_id
        self.zone = zone
        self.password = password
        self.base_url = f"https://api.brightdata.com/zone"
        self._proxies = []
    
    def get_proxy_list(self) -> List[ProxyConfig]:
        """Busca proxies da API Bright Data."""
        if not self._proxies:
            self.refresh_proxies()
        return self._proxies
    
    def refresh_proxies(self) -> bool:
        """Atualiza proxies via API."""
        try:
            # Implementar chamada real à API quando disponível
            # Por enquanto, usa endpoint de proxy direto
            proxy_host = f"brd.superproxy.io"
            proxy_port = 22225
            
            self._proxies = [ProxyConfig(
                host=proxy_host,
                port=proxy_port,
                username=f"{self.customer_id}-zone-{self.zone}",
                password=self.password,
                protocol="http"
            )]
            
            logger.info(f"Bright Data: {len(self._proxies)} proxies configurados")
            return True
            
        except Exception as e:
            logger.error(f"Erro ao atualizar proxies Bright Data: {e}")
            self._proxies = []  # Limpar lista em caso de erro
            return False


class SmartProxyProvider(ProxyProvider):
    """Integração com SmartProxy."""
    
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self._proxies = []
    
    def get_proxy_list(self) -> List[ProxyConfig]:
        """Retorna proxies SmartProxy."""
        if not self._proxies:
            self.refresh_proxies()
        return self._proxies
    
    def refresh_proxies(self) -> bool:
        """Configura proxies SmartProxy."""
        try:
            # SmartProxy usa endpoint único com rotação automática
            self._proxies = [ProxyConfig(
                host="gate.smartproxy.com",
                port=10000,
                username=self.username,
                password=self.password,
                protocol="http"
            )]
            
            logger.info(f"SmartProxy: {len(self._proxies)} proxies configurados")
            return True
            
        except Exception as e:
            logger.error(f"Erro ao configurar SmartProxy: {e}")
            self._proxies = []  # Limpar lista em caso de erro
            return False


class CustomProxyProvider(ProxyProvider):
    """Provider para proxies customizados (lista manual)."""
    
    def __init__(self, proxy_list: List[str]):
        self.proxy_list = proxy_list
        self._proxies = []
        self.refresh_proxies()
    
    def get_proxy_list(self) -> List[ProxyConfig]:
        return self._proxies
    
    def refresh_proxies(self) -> bool:
        """Parse da lista de proxies customizados."""
        try:
            self._proxies = []
            
            for proxy_str in self.proxy_list:
                # Formato: protocol://user:pass@host:port
                if "://" in proxy_str:
                    protocol, rest = proxy_str.split("://", 1)
                else:
                    protocol, rest = "http", proxy_str
                
                if "@" in rest:
                    auth, host_port = rest.split("@", 1)
                    username, password = auth.split(":", 1) if ":" in auth else (auth, "")
                else:
                    username, password, host_port = None, None, rest
                
                if ":" in host_port:
                    host, port = host_port.split(":", 1)
                    port = int(port)
                else:
                    host, port = host_port, 80
                
                self._proxies.append(ProxyConfig(
                    host=host,
                    port=port,
                    username=username,
                    password=password,
                    protocol=protocol
                ))
            
            logger.info(f"Custom: {len(self._proxies)} proxies configurados")
            return True
            
        except Exception as e:
            logger.error(f"Erro ao parsear proxies customizados: {e}")
            self._proxies = []  # Limpar lista em caso de erro
            return False


class ProxyService:
    """Serviço principal de gerenciamento de proxy."""
    
    def __init__(self):
        self.providers: List[ProxyProvider] = []
        self.current_proxy_index = 0
        self.failed_proxies = set()
        self.last_rotation = time.time()
        self.rotation_interval = 300  # 5 minutos
        
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Inicializa providers baseado nas variáveis de ambiente."""
        
        # Bright Data
        if all([
            os.getenv('BRIGHT_DATA_CUSTOMER_ID'),
            os.getenv('BRIGHT_DATA_ZONE'),
            os.getenv('BRIGHT_DATA_PASSWORD')
        ]):
            provider = BrightDataProvider(
                customer_id=os.getenv('BRIGHT_DATA_CUSTOMER_ID'),
                zone=os.getenv('BRIGHT_DATA_ZONE'),
                password=os.getenv('BRIGHT_DATA_PASSWORD')
            )
            self.providers.append(provider)
            logger.info("Bright Data provider inicializado")
        
        # SmartProxy
        if all([
            os.getenv('SMARTPROXY_USERNAME'),
            os.getenv('SMARTPROXY_PASSWORD')
        ]):
            provider = SmartProxyProvider(
                username=os.getenv('SMARTPROXY_USERNAME'),
                password=os.getenv('SMARTPROXY_PASSWORD')
            )
            self.providers.append(provider)
            logger.info("SmartProxy provider inicializado")
        
        # Custom proxies
        custom_proxies = os.getenv('CUSTOM_PROXIES', '').split(',')
        if custom_proxies and custom_proxies[0].strip():
            provider = CustomProxyProvider([p.strip() for p in custom_proxies if p.strip()])
            self.providers.append(provider)
            logger.info(f"Custom provider inicializado com {len(custom_proxies)} proxies")
    
    def get_next_proxy(self) -> Optional[ProxyConfig]:
        """Retorna próximo proxy disponível (round-robin)."""
        if not self.providers:
            return None
        
        # Verificar se precisa rotacionar
        current_time = time.time()
        if current_time - self.last_rotation > self.rotation_interval:
            self._rotate_proxies()
            self.last_rotation = current_time
        
        # Buscar próximo proxy válido
        attempts = 0
        max_attempts = len(self.get_all_proxies())
        
        while attempts < max_attempts:
            all_proxies = self.get_all_proxies()
            if not all_proxies:
                return None
            
            proxy = all_proxies[self.current_proxy_index % len(all_proxies)]
            self.current_proxy_index += 1
            attempts += 1
            
            # Verificar se proxy não está na lista de falhas
            proxy_key = f"{proxy.host}:{proxy.port}"
            if proxy_key not in self.failed_proxies:
                return proxy
        
        # Se todos falharam, resetar e tentar novamente
        logger.warning("Todos os proxies falharam, resetando lista")
        self.failed_proxies.clear()
        return all_proxies[0] if all_proxies else None
    
    def get_all_proxies(self) -> List[ProxyConfig]:
        """Retorna todos os proxies disponíveis."""
        all_proxies = []
        for provider in self.providers:
            try:
                all_proxies.extend(provider.get_proxy_list())
            except Exception as e:
                logger.error(f"Erro ao buscar proxies do provider: {e}")
        
        return all_proxies
    
    def mark_proxy_failed(self, proxy: ProxyConfig):
        """Marca proxy como falho."""
        proxy_key = f"{proxy.host}:{proxy.port}"
        self.failed_proxies.add(proxy_key)
        logger.warning(f"Proxy marcado como falho: {proxy_key}")
    
    def mark_proxy_success(self, proxy: ProxyConfig):
        """Remove proxy da lista de falhas."""
        proxy_key = f"{proxy.host}:{proxy.port}"
        self.failed_proxies.discard(proxy_key)
    
    def _rotate_proxies(self):
        """Rotaciona índice para distribuir uso."""
        total_proxies = len(self.get_all_proxies())
        if total_proxies > 0:
            self.current_proxy_index = (self.current_proxy_index + 1) % total_proxies
    
    def refresh_all_providers(self) -> bool:
        """Atualiza todos os providers."""
        success = True
        for provider in self.providers:
            try:
                if not provider.refresh_proxies():
                    success = False
            except Exception as e:
                logger.error(f"Erro ao atualizar provider: {e}")
                success = False
        
        return success
    
    def get_proxy_url(self, proxy: ProxyConfig) -> str:
        """Retorna URL formatada do proxy."""
        if proxy.username and proxy.password:
            return f"{proxy.protocol}://{proxy.username}:{proxy.password}@{proxy.host}:{proxy.port}"
        else:
            return f"{proxy.protocol}://{proxy.host}:{proxy.port}"
    
    def test_proxy(self, proxy: ProxyConfig) -> bool:
        """Testa se proxy está funcionando."""
        try:
            proxy_url = self.get_proxy_url(proxy)
            proxies = {
                'http': proxy_url,
                'https': proxy_url
            }
            
            response = requests.get(
                'http://httpbin.org/ip',
                proxies=proxies,
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Proxy testado com sucesso: {proxy.host}:{proxy.port}")
                return True
            
        except Exception as e:
            logger.error(f"Erro ao testar proxy {proxy.host}:{proxy.port}: {e}")
        
        return False
    
    def get_status(self) -> Dict:
        """Retorna status do serviço de proxy."""
        return {
            'enabled': len(self.providers) > 0,
            'providers_count': len(self.providers),
            'total_proxies': len(self.get_all_proxies()),
            'failed_proxies': len(self.failed_proxies),
            'current_index': self.current_proxy_index,
            'last_rotation': self.last_rotation,
            'rotation_interval': self.rotation_interval
        }
