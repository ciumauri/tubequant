"""
Serviço de dados híbridos (YouTube API + scraping).
Integra yt-dlp e Playwright para dados complementares.
"""
import os
import json
import logging
from typing import Dict, List, Optional, Tuple, Any
from abc import ABC, abstractmethod
import asyncio
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import Column, String, Integer, Boolean, Text
import aiohttp

from app.models.user import User
from app.models.hybrid_config import HybridConfig

logger = logging.getLogger(__name__)




class DataSource(ABC):
    """Interface abstrata para fontes de dados."""
    
    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        """Testa conexão com a fonte de dados."""
        pass
    
    @abstractmethod
    async def get_status(self) -> Dict[str, Any]:
        """Retorna status atual da fonte."""
        pass


class YouTubeAPISource(DataSource):
    """Fonte de dados usando YouTube Data API."""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    async def test_connection(self) -> Dict[str, Any]:
        """Testa API key do YouTube."""
        logger.info(f"Testing YouTube API key: {self.api_key[:10] if self.api_key else 'None'}...")
        
        try:
            if not self.api_key or len(self.api_key) < 10:
                logger.warning("API key inválida ou ausente")
                return {
                    "status": "error", 
                    "message": "Por favor, insira uma chave de API válida do YouTube"
                }
            
            # Teste real com YouTube Data API
            url = "https://www.googleapis.com/youtube/v3/search"
            params = {
                "part": "snippet",
                "q": "test",
                "maxResults": 1,
                "key": self.api_key
            }
            
            logger.info(f"Making request to YouTube API: {url}")
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    logger.info(f"YouTube API response status: {response.status}")
                    
                    if response.status == 200:
                        data = await response.json()
                        logger.info("YouTube API test successful")
                        return {
                            "status": "success",
                            "message": "API key válida e funcionando perfeitamente!",
                            "details": {
                                "quota_limit": 10000,  # Padrão YouTube API v3
                                "quota_used": self._estimate_quota_cost(data),
                                "test_result": data.get("items", [])
                            }
                        }
                    elif response.status == 400:
                        error_data = await response.json()
                        logger.error(f"YouTube API 400 error: {error_data}")
                        return {
                            "status": "error",
                            "message": "Chave de API inválida. Verifique se a chave está correta e não expirou."
                        }
                    elif response.status == 403:
                        error_data = await response.json()
                        logger.error(f"YouTube API 403 error: {error_data}")
                        return {
                            "status": "error", 
                            "message": "Acesso negado. Verifique se a API key tem as permissões necessárias para a YouTube Data API v3."
                        }
                    else:
                        logger.error(f"YouTube API unexpected status {response.status}")
                        return {
                            "status": "error",
                            "message": f"Erro ao conectar com YouTube API (código {response.status}). Tente novamente mais tarde."
                        }
                        
        except aiohttp.ClientError as e:
            logger.error(f"YouTube API connection error: {e}")
            return {
                "status": "error",
                "message": "Erro de conexão com YouTube API. Verifique sua conexão com a internet."
            }
        except Exception as e:
            logger.error(f"YouTube API unexpected error: {e}")
            return {
                "status": "error",
                "message": "Ocorreu um erro inesperado ao validar a API key. Tente novamente."
            }
    
    def _estimate_quota_cost(self, response_data: Dict) -> int:
        """Estima o custo de quota da chamada à API."""
        # Search request custa 100 unidades
        # Mais info: https://developers.google.com/youtube/v3/getting-started#quota
        base_cost = 100
        
        # Adicionar custo por item retornado
        items = response_data.get("items", [])
        additional_cost = len(items) * 1  # 1 unidade por item
        
        return base_cost + additional_cost
    
    async def get_status(self) -> Dict[str, Any]:
        """Retorna status da YouTube API."""
        return {
            "status": "active" if self.api_key else "disabled",
            "message": "YouTube Data API pronta" if self.api_key else "API key não configurada"
        }
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict[str, Any]]:
        """Busca vídeos de um canal usando YouTube Data API."""
        try:
            from app.services.youtube_videos import fetch_channel_videos as fetch_videos
            # A função é síncrona, então precisamos executá-la em um executor
            loop = asyncio.get_event_loop()
            videos = await loop.run_in_executor(None, fetch_videos, channel_id, self.api_key, max_results)
            return videos
        except Exception as e:
            logger.error(f"Erro ao buscar vídeos do canal {channel_id}: {e}")
            return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Busca metadados de um vídeo (não implementado para YouTube API)."""
        # YouTube API não tem método direto para buscar metadados de um único vídeo
        # Seria necessário usar videos.list, mas isso não está implementado aqui
        return None


class YTDLPSource(DataSource):
    """Fonte de dados usando yt-dlp."""
    
    def __init__(self, use_proxy: bool = False):
        self.use_proxy = use_proxy
        self._ytdlp_options = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
        }
        if use_proxy:
            proxy_url = os.environ.get('PROXY_URL')
            if proxy_url:
                self._ytdlp_options['proxy'] = proxy_url
    
    async def test_connection(self) -> Dict[str, Any]:
        """Testa instalação do yt-dlp."""
        try:
            # Simulação - implementar teste real do yt-dlp
            import subprocess
            result = subprocess.run(['yt-dlp', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                return {
                    "status": "success",
                    "message": f"yt-dlp instalado: {result.stdout.strip()}",
                    "version": result.stdout.strip()
                }
            else:
                return {
                    "status": "error",
                    "message": "yt-dlp não encontrado ou não instalado"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Erro ao testar yt-dlp: {str(e)}"
            }
    
    async def get_status(self) -> Dict[str, Any]:
        """Retorna status do yt-dlp."""
        return {
            "status": "active" if self.use_proxy else "disabled",
            "message": "yt-dlp pronto" if self.use_proxy else "yt-dlp desabilitado"
        }
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict[str, Any]]:
        """Busca vídeos de um canal usando yt-dlp."""
        try:
            import yt_dlp
            from datetime import datetime
            
            # Construir URL do canal
            if channel_id.startswith('UC') or channel_id.startswith('@'):
                channel_url = f"https://www.youtube.com/{channel_id}/videos"
            else:
                channel_url = f"https://www.youtube.com/channel/{channel_id}/videos"
            
            # Executar yt-dlp em executor para não bloquear
            loop = asyncio.get_event_loop()
            
            def extract_videos():
                with yt_dlp.YoutubeDL(self._ytdlp_options) as ydl:
                    info = ydl.extract_info(channel_url, download=False)
                    if not info or 'entries' not in info:
                        return []
                    
                    videos = []
                    for entry in info.get('entries', [])[:max_results]:
                        if not entry:
                            continue
                        
                        # Converter para formato padrão
                        video_data = {
                            'id': entry.get('id'),
                            'title': entry.get('title'),
                            'duration': entry.get('duration'),
                            'view_count': entry.get('view_count', 0),
                            'like_count': entry.get('like_count', 0),
                            'url': entry.get('url') or entry.get('webpage_url'),
                            'description': entry.get('description'),
                            'tags': entry.get('tags', []),
                            'categories': entry.get('categories', []),
                            'is_live': entry.get('is_live', False),
                            'was_live': entry.get('was_live', False),
                        }
                        
                        # Adicionar data de publicação se disponível
                        upload_date = entry.get('upload_date')
                        if upload_date:
                            try:
                                video_data['published_at'] = datetime.strptime(upload_date, '%Y%m%d')
                            except:
                                pass
                        
                        videos.append(video_data)
                    
                    return videos
            
            videos = await loop.run_in_executor(None, extract_videos)
            return videos
            
        except Exception as e:
            logger.error(f"Erro ao buscar vídeos com yt-dlp para canal {channel_id}: {e}")
            return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Busca metadados de um vídeo usando yt-dlp."""
        try:
            import yt_dlp
            from datetime import datetime
            
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            
            loop = asyncio.get_event_loop()
            
            def extract_metadata():
                with yt_dlp.YoutubeDL(self._ytdlp_options) as ydl:
                    info = ydl.extract_info(video_url, download=False)
                    if not info:
                        return None
                    
                    # Extrair thumbnail
                    thumbnail = info.get('thumbnail') or info.get('thumbnails', [{}])[0].get('url') if info.get('thumbnails') else None
                    if not thumbnail:
                        # Tentar construir URL padrão do YouTube
                        video_id = info.get('id')
                        if video_id:
                            thumbnail = f'https://img.youtube.com/vi/{video_id}/default.jpg'
                    
                    return {
                        'id': info.get('id'),
                        'title': info.get('title'),
                        'description': info.get('description'),
                        'duration': info.get('duration'),
                        'view_count': info.get('view_count', 0),
                        'like_count': info.get('like_count', 0),
                        'comment_count': info.get('comment_count', 0),
                        'tags': info.get('tags', []),
                        'categories': info.get('categories', []),
                        'thumbnail': thumbnail,
                        'uploader': info.get('uploader'),
                        'uploader_id': info.get('uploader_id'),
                        'webpage_url': info.get('webpage_url'),
                        'channel': info.get('uploader') or info.get('channel'),
                        'channel_id': info.get('uploader_id') or info.get('channel_id'),
                    }
            
            metadata = await loop.run_in_executor(None, extract_metadata)
            return metadata
            
        except Exception as e:
            logger.error(f"Erro ao buscar metadados com yt-dlp para vídeo {video_id}: {e}")
            return None


class PlaywrightSource(DataSource):
    """Fonte de dados usando Playwright."""
    
    def __init__(self, use_proxy: bool = False):
        self.use_proxy = use_proxy
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict[str, Any]]:
        """Busca vídeos de um canal usando Playwright (não implementado)."""
        # Playwright scraping não está implementado ainda
        return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Busca metadados de um vídeo usando Playwright (não implementado)."""
        # Playwright scraping não está implementado ainda
        return None
    
    async def fetch_trending_videos(self, country: str = "US") -> List[Dict[str, Any]]:
        """Busca vídeos trending usando Playwright (não implementado)."""
        # Playwright scraping não está implementado ainda
        return []
    
    async def test_connection(self) -> Dict[str, Any]:
        """Testa instalação do Playwright."""
        try:
            # Usar API assíncrona do Playwright
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                await browser.close()
                return {
                    "status": "success",
                    "message": "Playwright instalado e funcionando",
                    "details": {
                        "browsers_available": ["chromium", "firefox", "webkit"]
                    }
                }
        except Exception as e:
            logger.error(f"Erro ao testar Playwright: {e}")
            return {
                "status": "error",
                "message": f"Playwright não encontrado ou erro: {str(e)}"
            }
    
    async def get_status(self) -> Dict[str, Any]:
        """Retorna status do Playwright."""
        return {
            "status": "active" if self.use_proxy else "disabled",
            "message": "Playwright pronto" if self.use_proxy else "Playwright desabilitado"
        }


class HybridDataService:
    """Serviço principal para gerenciar configurações híbridas."""
    
    def __init__(self, db: Session, user_id: str):
        self.db = db
        self.user_id = user_id
        self._sources = {}
    
    def _get_config_from_db(self) -> Dict[str, Any]:
        """Busca configuração do banco de dados."""
        try:
            config = self.db.query(HybridConfig).filter(HybridConfig.user_id == self.user_id).first()
            if config:
                return json.loads(config.config_json)
            else:
                # Configuração padrão
                return {
                    "youtube_api": {
                        "enabled": False,
                        "api_key": None,
                        "quota_limit": 10000
                    },
                    "ytdlp": {
                        "enabled": False,
                        "use_proxy": False
                    },
                    "playwright": {
                        "enabled": False,
                        "use_proxy": False
                    },
                    "suno_api": {
                        "enabled": False,
                        "api_key": None
                    },
                    "audio_api": {
                        "enabled": False,
                        "provider": None,
                        "provider_config": {}
                    }
                }
        except Exception as e:
            logger.error(f"Erro ao buscar config do DB: {e}")
            return {}
    
    def _save_config_to_db(self, config: Dict[str, Any]) -> bool:
        """Salva configuração no banco de dados."""
        try:
            existing_config = self.db.query(HybridConfig).filter(HybridConfig.user_id == self.user_id).first()
            config_json = json.dumps(config)
            
            if existing_config:
                existing_config.config_json = config_json
                existing_config.updated_at = datetime.utcnow()
            else:
                new_config = HybridConfig(
                    user_id=self.user_id,
                    config_json=config_json
                )
                self.db.add(new_config)
            
            self.db.commit()
            logger.info(f"Configuração salva para usuário {self.user_id}")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar config no DB: {e}")
            self.db.rollback()
            return False
    
    def get_config(self) -> Dict[str, Any]:
        """Retorna configuração atual."""
        return self._get_config_from_db()
    
    def save_config(self, config: Dict[str, Any]) -> bool:
        """Salva nova configuração."""
        return self._save_config_to_db(config)
    
    def _get_source(self, source_type: str, config: Dict[str, Any]) -> DataSource:
        """Cria instância da fonte de dados."""
        if source_type == "youtube_api":
            api_key = config.get("api_key")
            logger.info(f"API key recebida no _get_source: {repr(api_key)}")
            logger.info(f"API key length: {len(api_key) if api_key else 0}")
            if not api_key or len(api_key) < 10:
                logger.error("API key rejeitada: vazia ou muito curta")
                raise ValueError("API key do YouTube é inválida ou ausente")
            logger.info("API key aceita, criando YouTubeAPISource")
            return YouTubeAPISource(api_key)
        elif source_type == "ytdlp":
            return YTDLPSource(config.get("use_proxy", False))
        elif source_type == "playwright":
            return PlaywrightSource(config.get("use_proxy", False))
        else:
            raise ValueError(f"Fonte desconhecida: {source_type}")
    
    async def test_source(self, source_type: str) -> Dict[str, Any]:
        """Testa uma fonte de dados específica."""
        config = self.get_config().get(source_type, {})
        logger.info(f"Configuração encontrada para {source_type}: {config}")
        source = self._get_source(source_type, config)
        return await source.test_connection()
    
    async def get_sources_status(self) -> Dict[str, Dict[str, Any]]:
        """Retorna status de todas as fontes."""
        config = self.get_config()
        status = {}
        
        for source_type in ["youtube_api", "ytdlp", "playwright"]:
            source_config = config.get(source_type, {})
            if source_config.get("enabled", False):
                source = self._get_source(source_type, source_config)
                status[source_type] = await source.get_status()
            else:
                status[source_type] = {
                    "status": "disabled",
                    "message": "Fonte desabilitada"
                }
        
        return status






