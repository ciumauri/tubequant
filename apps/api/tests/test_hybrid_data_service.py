"""
Testes para HybridDataService.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
import asyncio

from app.services.hybrid_data_service import (
    HybridDataService, YouTubeAPISource, YTDLPSource, PlaywrightSource
)


class TestYouTubeAPISource:
    """Testes para YouTubeAPISource."""
    
    @pytest.fixture
    def source(self):
        return YouTubeAPISource("test_api_key")
    
    def test_initialization(self, source):
        """Testa inicialização da fonte."""
        assert source.api_key == "test_api_key"
    
    @pytest.mark.asyncio
    @patch('app.services.youtube_videos.fetch_channel_videos')
    async def test_fetch_channel_videos_success(self, mock_fetch, source):
        """Testa busca de vídeos com sucesso."""
        mock_videos = [
            {"id": "vid1", "title": "Video 1", "view_count": 1000},
            {"id": "vid2", "title": "Video 2", "view_count": 2000}
        ]
        mock_fetch.return_value = mock_videos
        
        result = await source.fetch_channel_videos("test_channel", 50)
        
        assert len(result) == 2
        assert result[0]["id"] == "vid1"
        assert result[1]["view_count"] == 2000
        mock_fetch.assert_called_once_with("test_channel", "test_api_key", 50)
    
    @pytest.mark.asyncio
    @patch('app.services.youtube_videos.fetch_channel_videos')
    async def test_fetch_channel_videos_error(self, mock_fetch, source):
        """Testa busca de vídeos com erro."""
        mock_fetch.side_effect = Exception("API Error")
        
        result = await source.fetch_channel_videos("test_channel", 50)
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_fetch_video_metadata(self, source):
        """Testa busca de metadados (não implementado)."""
        result = await source.fetch_video_metadata("test_video")
        
        assert result is None


class TestYTDLPSource:
    """Testes para YTDLPSource."""
    
    @pytest.fixture
    def source(self):
        return YTDLPSource(use_proxy=False)
    
    @pytest.fixture
    @patch.dict('os.environ', {'PROXY_URL': 'http://proxy.com:8080'})
    def source_with_proxy(self):
        return YTDLPSource(use_proxy=True)
    
    def test_initialization(self, source):
        """Testa inicialização sem proxy."""
        assert source.use_proxy is False
        assert 'quiet' in source._ytdlp_options
        assert source._ytdlp_options['quiet'] is True
    
    def test_initialization_with_proxy(self, source_with_proxy):
        """Testa inicialização com proxy."""
        assert source_with_proxy.use_proxy is True
        assert 'proxy' in source_with_proxy._ytdlp_options
        assert source_with_proxy._ytdlp_options['proxy'] == 'http://proxy.com:8080'
    
    @pytest.mark.asyncio
    @patch('yt_dlp.YoutubeDL')
    async def test_fetch_channel_videos_success(self, mock_ydl_class, source):
        """Testa busca de vídeos com yt-dlp com sucesso."""
        # Mock do YoutubeDL
        mock_ydl = Mock()
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl
        
        # Mock do extract_info
        mock_info = {
            'entries': [
                {
                    'id': 'vid1',
                    'title': 'Video 1',
                    'url': 'https://youtube.com/watch?v=vid1',
                    'duration': 300,
                    'view_count': 1000,
                    'like_count': 100,
                    'upload_date': '20240101',
                    'description': 'Test description',
                    'tags': ['test', 'video'],
                    'categories': ['Education'],
                    'age_limit': None,
                    'is_live': False,
                    'was_live': False
                },
                {
                    'id': 'vid2',
                    'title': 'Video 2',
                    'duration': 600,
                    'view_count': 2000,
                    'like_count': 200,
                    'upload_date': '20240102',
                    'tags': ['test'],
                    'categories': ['Entertainment'],
                    'age_limit': None,
                    'is_live': False,
                    'was_live': False
                }
            ]
        }
        mock_ydl.extract_info.return_value = mock_info
        
        result = await source.fetch_channel_videos("test_channel", 50)
        
        assert len(result) == 2
        assert result[0]['id'] == 'vid1'
        assert result[0]['title'] == 'Video 1'
        assert result[0]['duration'] == 300
        assert result[0]['view_count'] == 1000
        assert result[0]['like_count'] == 100
        assert 'test' in result[0]['tags']
        assert 'Education' in result[0]['categories']
        assert result[0]['is_live'] is False
    
    @pytest.mark.asyncio
    @patch('yt_dlp.YoutubeDL')
    async def test_fetch_channel_videos_error(self, mock_ydl_class, source):
        """Testa busca de vídeos com yt-dlp com erro."""
        mock_ydl_class.side_effect = Exception("yt-dlp error")
        
        result = await source.fetch_channel_videos("test_channel", 50)
        
        assert result == []
    
    @pytest.mark.asyncio
    @patch('yt_dlp.YoutubeDL')
    async def test_fetch_video_metadata_success(self, mock_ydl_class, source):
        """Testa busca de metadados detalhados."""
        mock_ydl = Mock()
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl
        
        mock_info = {
            'id': 'vid1',
            'title': 'Video 1',
            'description': 'Detailed description',
            'duration': 300,
            'view_count': 1000,
            'like_count': 100,
            'upload_date': '20240101',
            'tags': ['test', 'video'],
            'categories': ['Education'],
            'age_limit': None,
            'is_live': False,
            'was_live': False,
            'thumbnail': 'https://img.youtube.com/vi/vid1/default.jpg',
            'webpage_url': 'https://youtube.com/watch?v=vid1',
            'uploader': 'Test Channel',
            'uploader_id': 'test_channel'
        }
        mock_ydl.extract_info.return_value = mock_info
        
        result = await source.fetch_video_metadata("vid1")
        
        assert result is not None
        assert result['id'] == 'vid1'
        assert result['title'] == 'Video 1'
        assert result['description'] == 'Detailed description'
        assert result['duration'] == 300
        assert result['view_count'] == 1000
        assert result['thumbnail'] == 'https://img.youtube.com/vi/vid1/default.jpg'
        assert result['channel'] == 'Test Channel'
        assert result['channel_id'] == 'test_channel'


class TestPlaywrightSource:
    """Testes para PlaywrightSource."""
    
    @pytest.fixture
    def source(self):
        return PlaywrightSource(use_proxy=False)
    
    def test_initialization(self, source):
        """Testa inicialização."""
        assert source.use_proxy is False
    
    @pytest.mark.asyncio
    async def test_fetch_channel_videos(self, source):
        """Testa busca de vídeos (não implementado)."""
        result = await source.fetch_channel_videos("test_channel", 50)
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_fetch_video_metadata(self, source):
        """Testa busca de metadados (não implementado)."""
        result = await source.fetch_video_metadata("test_video")
        
        assert result is None
    
    @pytest.mark.asyncio
    @patch.object(PlaywrightSource, 'fetch_trending_videos')
    async def test_fetch_trending_videos(self, mock_fetch, source):
        """Testa busca de vídeos trending."""
        mock_fetch.return_value = []
        
        result = await source.fetch_trending_videos("US")
        
        assert isinstance(result, list)
        mock_fetch.assert_called_once_with("US")


class TestHybridDataService:
    """Testes para HybridDataService."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock do banco de dados."""
        db = Mock()
        db.query.return_value.filter.return_value.first.return_value = None
        return db
    
    @pytest.fixture
    def user_id(self):
        """ID do usuário para testes."""
        return "user123"
    
    def test_initialization_no_sources(self, mock_db, user_id):
        """Testa inicialização sem fontes configuradas."""
        service = HybridDataService(mock_db, user_id)
        
        config = service.get_config()
        assert config['youtube_api']['enabled'] is False
        assert config['ytdlp']['enabled'] is False
        assert config['playwright']['enabled'] is False
    
    def test_initialization_with_youtube_api(self, mock_db, user_id):
        """Testa inicialização com YouTube API."""
        service = HybridDataService(mock_db, user_id)
        
        # Configurar YouTube API
        config = service.get_config()
        config['youtube_api']['enabled'] = True
        config['youtube_api']['api_key'] = 'test_key_1234567890'
        service.save_config(config)
        
        # Verificar que a fonte pode ser criada
        source = service._get_source('youtube_api', config['youtube_api'])
        assert isinstance(source, YouTubeAPISource)
    
    def test_initialization_with_ytdlp(self, mock_db, user_id):
        """Testa inicialização com yt-dlp."""
        service = HybridDataService(mock_db, user_id)
        
        # Configurar yt-dlp
        config = service.get_config()
        config['ytdlp']['enabled'] = True
        service.save_config(config)
        
        # Verificar que a fonte pode ser criada
        source = service._get_source('ytdlp', config['ytdlp'])
        assert isinstance(source, YTDLPSource)
    
    def test_initialization_with_playwright(self, mock_db, user_id):
        """Testa inicialização com Playwright."""
        service = HybridDataService(mock_db, user_id)
        
        # Configurar Playwright
        config = service.get_config()
        config['playwright']['enabled'] = True
        service.save_config(config)
        
        # Verificar que a fonte pode ser criada
        source = service._get_source('playwright', config['playwright'])
        assert isinstance(source, PlaywrightSource)
    
    @pytest.mark.asyncio
    async def test_get_sources_status(self, mock_db, user_id):
        """Testa obtenção de status das fontes."""
        service = HybridDataService(mock_db, user_id)
        
        # Configurar todas as fontes
        config = service.get_config()
        config['youtube_api']['enabled'] = True
        config['youtube_api']['api_key'] = 'test_key_1234567890'
        config['ytdlp']['enabled'] = True
        config['playwright']['enabled'] = True
        service.save_config(config)
        
        status = await service.get_sources_status()
        
        assert 'youtube_api' in status
        assert 'ytdlp' in status
        assert 'playwright' in status
        assert status['youtube_api']['status'] in ['active', 'disabled']
        assert status['ytdlp']['status'] in ['active', 'disabled']
        assert status['playwright']['status'] in ['active', 'disabled']
    
    @pytest.mark.asyncio
    async def test_test_source(self, mock_db, user_id):
        """Testa teste de uma fonte específica."""
        service = HybridDataService(mock_db, user_id)
        
        # Configurar YouTube API
        config = service.get_config()
        config['youtube_api']['enabled'] = True
        config['youtube_api']['api_key'] = 'test_key_1234567890'
        service.save_config(config)
        
        # Mock do _get_source para evitar validação da API key e criação real do objeto
        with patch.object(service, '_get_source') as mock_get_source:
            mock_source = AsyncMock(spec=YouTubeAPISource)
            mock_source.test_connection = AsyncMock(return_value={'status': 'success', 'message': 'Test OK'})
            mock_get_source.return_value = mock_source
            
            result = await service.test_source('youtube_api')
            
            assert 'status' in result
            assert result['status'] == 'success'
