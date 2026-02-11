"""
Serviço de dados híbridos (YouTube API + scraping).
Integra yt-dlp e Playwright para dados complementares.
"""
import os
import logging
from typing import Dict, List, Optional, Tuple
from abc import ABC, abstractmethod
import asyncio
from datetime import datetime

logger = logging.getLogger(__name__)


class DataSource(ABC):
    """Interface abstrata para fontes de dados."""
    
    @abstractmethod
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict]:
        """Busca vídeos de um canal."""
        pass
    
    @abstractmethod
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict]:
        """Busca metadados detalhados de um vídeo."""
        pass


class YouTubeAPISource(DataSource):
    """Fonte de dados usando YouTube Data API (existente)."""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict]:
        """Implementação usando YouTube API existente."""
        try:
            from app.services.youtube_videos import fetch_channel_videos
            # Função síncrona existente - wrapper para async
            return await asyncio.get_event_loop().run_in_executor(
                None, fetch_channel_videos, channel_id, max_results
            )
        except Exception as e:
            logger.error(f"Erro ao buscar vídeos via YouTube API: {e}")
            return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict]:
        """Busca metadados via YouTube API."""
        try:
            # Implementar usando API do YouTube se necessário
            return None
        except Exception as e:
            logger.error(f"Erro ao buscar metadados via API: {e}")
            return None


class YTDLPSource(DataSource):
    """Fonte de dados usando yt-dlp (scraping)."""
    
    def __init__(self, use_proxy: bool = False):
        self.use_proxy = use_proxy
        self._ytdlp_options = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'ignoreerrors': True,
        }
        
        # Configurar proxy se habilitado
        if use_proxy and os.getenv('PROXY_URL'):
            self._ytdlp_options['proxy'] = os.getenv('PROXY_URL')
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict]:
        """Busca vídeos do canal usando yt-dlp."""
        try:
            import yt_dlp
            
            # URL do canal
            channel_url = f"https://www.youtube.com/channel/{channel_id}/videos"
            
            ydl_opts = {
                **self._ytdlp_options,
                'playlistend': max_results,
                'extract_flat': True,  # Apenas metadados básicos
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(channel_url, download=False)
                
                videos = []
                if 'entries' in info:
                    for entry in info['entries'][:max_results]:
                        if entry:
                            videos.append({
                                'id': entry.get('id'),
                                'title': entry.get('title'),
                                'url': entry.get('url'),
                                'duration': entry.get('duration'),
                                'view_count': entry.get('view_count'),
                                'like_count': entry.get('like_count'),
                                'upload_date': entry.get('upload_date'),
                                'description': entry.get('description'),
                                'tags': entry.get('tags', []),
                                'categories': entry.get('categories', []),
                                'age_limit': entry.get('age_limit'),
                                'is_live': entry.get('is_live', False),
                                'was_live': entry.get('was_live', False),
                            })
                
                return videos
                
        except Exception as e:
            logger.error(f"Erro ao buscar vídeos com yt-dlp: {e}")
            return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict]:
        """Busca metadados detalhados do vídeo."""
        try:
            import yt_dlp
            
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            
            ydl_opts = {
                **self._ytdlp_options,
                'extract_flat': False,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                
                return {
                    'id': info.get('id'),
                    'title': info.get('title'),
                    'description': info.get('description'),
                    'duration': info.get('duration'),
                    'view_count': info.get('view_count'),
                    'like_count': info.get('like_count'),
                    'upload_date': info.get('upload_date'),
                    'tags': info.get('tags', []),
                    'categories': info.get('categories', []),
                    'age_limit': info.get('age_limit'),
                    'is_live': info.get('is_live', False),
                    'was_live': info.get('was_live', False),
                    'thumbnail': info.get('thumbnail'),
                    'webpage_url': info.get('webpage_url'),
                    'channel': info.get('uploader'),
                    'channel_id': info.get('uploader_id'),
                }
                
        except Exception as e:
            logger.error(f"Erro ao buscar metadados com yt-dlp: {e}")
            return None


class PlaywrightSource(DataSource):
    """Fonte de dados usando Playwright para páginas web."""
    
    def __init__(self, headless: bool = True, use_proxy: bool = False):
        self.headless = headless
        self.use_proxy = use_proxy
    
    async def fetch_channel_videos(self, channel_id: str, max_results: int = 50) -> List[Dict]:
        """Busca vídeos via Playwright (útil para trending/páginas especiais)."""
        # Implementação futura para scraping de trending
        return []
    
    async def fetch_video_metadata(self, video_id: str) -> Optional[Dict]:
        """Busca metadados via Playwright."""
        # Implementação futura para dados não disponíveis na API
        return None
    
    async def fetch_trending_videos(self, country_code: str = "US") -> List[Dict]:
        """Busca vídeos em trending por país."""
        try:
            from playwright.async_api import async_playwright
            
            trending_url = f"https://www.youtube.com/feed/trending?bp=4gIuCggvbS8wNGZrbmIyUgIIKAE%3D"
            
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                page = await browser.new_page()
                
                # Configurar proxy se necessário
                if self.use_proxy and os.getenv('PROXY_URL'):
                    # Implementar configuração de proxy
                    pass
                
                await page.goto(trending_url)
                await page.wait_for_timeout(3000)  # Aguardar carregar
                
                # Extrair vídeos (implementar seletor CSS)
                videos = []
                # TODO: Implementar extração de trending
                
                await browser.close()
                return videos
                
        except Exception as e:
            logger.error(f"Erro ao buscar trending com Playwright: {e}")
            return []


class HybridDataService:
    """Serviço principal que combina múltiplas fontes de dados."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.sources = []
        
        # Adicionar fontes em ordem de prioridade
        if api_key:
            self.sources.append(YouTubeAPISource(api_key))
        
        # Adicionar yt-dlp se habilitado
        if os.getenv('ENABLE_YTDLP', '').lower() == 'true':
            use_proxy = os.getenv('ENABLE_PROXY', '').lower() == 'true'
            self.sources.append(YTDLPSource(use_proxy=use_proxy))
        
        # Adicionar Playwright se habilitado
        if os.getenv('ENABLE_PLAYWRIGHT', '').lower() == 'true':
            use_proxy = os.getenv('ENABLE_PROXY', '').lower() == 'true'
            self.sources.append(PlaywrightSource(use_proxy=use_proxy))
        
        logger.info(f"HybridDataService inicializado com {len(self.sources)} fontes")
    
    async def fetch_channel_videos_fallback(
        self, 
        channel_id: str, 
        max_results: int = 50
    ) -> Tuple[List[Dict], str]:
        """
        Busca vídeos com fallback entre fontes.
        Retorna (videos, source_name).
        """
        errors = []
        
        for source in self.sources:
            try:
                videos = await source.fetch_channel_videos(channel_id, max_results)
                if videos:
                    source_name = source.__class__.__name__
                    logger.info(f"Sucesso: {len(videos)} vídeos de {source_name}")
                    return videos, source_name
            except Exception as e:
                errors.append(f"{source.__class__.__name__}: {str(e)}")
                continue
        
        logger.error(f"Todas as fontes falharam: {errors}")
        return [], "none"
    
    async def fetch_video_metadata_fallback(self, video_id: str) -> Tuple[Optional[Dict], str]:
        """Busca metadados com fallback."""
        for source in self.sources:
            try:
                metadata = await source.fetch_video_metadata(video_id)
                if metadata:
                    return metadata, source.__class__.__name__
            except Exception as e:
                logger.warning(f"Erro em {source.__class__.__name__}: {e}")
                continue
        
        return None, "none"
    
    async def fetch_trending_videos(self, country_code: str = "US") -> List[Dict]:
        """Busca vídeos em trending (apenas Playwright)."""
        for source in self.sources:
            if isinstance(source, PlaywrightSource):
                try:
                    return await source.fetch_trending_videos(country_code)
                except Exception as e:
                    logger.error(f"Erro ao buscar trending: {e}")
        
        return []
    
    async def fetch_video_comments(self, video_id: str, max_comments: int = 100) -> List[Dict]:
        """Busca comentários do vídeo (yt-dlp)."""
        try:
            import yt_dlp
            
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': True,
                'extract_flat': False,
                'getcomments': True,
                'max_comments': max_comments,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                comments = []
                
                if 'comments' in info:
                    for comment in info['comments'][:max_comments]:
                        comments.append({
                            'id': comment.get('id'),
                            'text': comment.get('text'),
                            'author': comment.get('author'),
                            'timestamp': comment.get('timestamp'),
                            'like_count': comment.get('like_count'),
                            'reply_count': comment.get('reply_count'),
                        })
                
                return comments
                
        except Exception as e:
            logger.error(f"Erro ao buscar comentários: {e}")
            return []
    
    def get_source_status(self) -> Dict[str, bool]:
        """Retorna status das fontes configuradas."""
        return {
            'youtube_api': any(isinstance(s, YouTubeAPISource) for s in self.sources),
            'ytdlp': any(isinstance(s, YTDLPSource) for s in self.sources),
            'playwright': any(isinstance(s, PlaywrightSource) for s in self.sources),
            'proxy_enabled': os.getenv('ENABLE_PROXY', '').lower() == 'true',
        }
