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
    @patch('app.services.hybrid_data_service.fetch_channel_videos')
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
        mock_fetch.assert_called_once_with("test_channel", 50)
    
    @pytest.mark.asyncio
    @patch('app.services.hybrid_data_service.fetch_channel_videos')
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
    def source_with_proxy(self):
        return YTDLPSource(use_proxy=True)
    
    def test_initialization(self, source):
        """Testa inicialização sem proxy."""
        assert source.use_proxy is False
        assert 'quiet' in source._ytdlp_options
        assert source._ytdlp_options['quiet'] is True
    
    @patch.dict('os.environ', {'PROXY_URL': 'http://proxy.com:8080'})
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
        assert result['uploader'] == 'Test Channel'
        assert result['uploader_id'] == 'test_channel'


class TestPlaywrightSource:
    """Testes para PlaywrightSource."""
    
    @pytest.fixture
    def source(self):
        return PlaywrightSource(headless=True, use_proxy=False)
    
    def test_initialization(self, source):
        """Testa inicialização."""
        assert source.headless is True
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
    @patch('playwright.async_api.async_playwright')
    async def test_fetch_trending_videos(self, mock_playwright, source):
        """Testa busca de vídeos trending."""
        # Mock do playwright
        mock_playwright_instance = AsyncMock()
        mock_playwright.return_value.__aenter__.return_value = mock_playwright_instance
        
        mock_browser = AsyncMock()
        mock_playwright_instance.chromium.launch.return_value = mock_browser
        
        mock_page = AsyncMock()
        mock_browser.new_page.return_value = mock_page
        
        # Simular página sem vídeos (implementação futura)
        result = await source.fetch_trending_videos("US")
        
        assert isinstance(result, list)
        mock_browser.close.assert_called_once()


class TestHybridDataService:
    """Testes para HybridDataService."""
    
    @patch.dict('os.environ', {}, clear=True)
    def test_initialization_no_sources(self):
        """Testa inicialização sem fontes configuradas."""
        service = HybridDataService()
        
        assert len(service.sources) == 0
        assert service.get_source_status()['youtube_api'] is False
        assert service.get_source_status()['ytdlp'] is False
        assert service.get_source_status()['playwright'] is False
    
    @patch.dict('os.environ', {'YOUTUBE_API_KEY': 'test_key'})
    def test_initialization_with_youtube_api(self):
        """Testa inicialização com YouTube API."""
        service = HybridDataService()
        
        assert len(service.sources) == 1
        assert isinstance(service.sources[0], YouTubeAPISource)
        assert service.get_source_status()['youtube_api'] is True
    
    @patch.dict('os.environ', {'ENABLE_YTDLP': 'true'})
    def test_initialization_with_ytdlp(self):
        """Testa inicialização com yt-dlp."""
        service = HybridDataService()
        
        assert len(service.sources) == 1
        assert isinstance(service.sources[0], YTDLPSource)
        assert service.get_source_status()['ytdlp'] is True
    
    @patch.dict('os.environ', {'ENABLE_PLAYWRIGHT': 'true'})
    def test_initialization_with_playwright(self):
        """Testa inicialização com Playwright."""
        service = HybridDataService()
        
        assert len(service.sources) == 1
        assert isinstance(service.sources[0], PlaywrightSource)
        assert service.get_source_status()['playwright'] is True
    
    @pytest.mark.asyncio
    async def test_fetch_channel_videos_fallback_success(self):
        """Testa fallback com sucesso na primeira fonte."""
        service = HybridDataService()
        
        # Mock da primeira fonte
        mock_source1 = AsyncMock()
        mock_source1.__class__.__name__ = "MockSource1"
        mock_videos = [{"id": "vid1", "title": "Video 1"}]
        mock_source1.fetch_channel_videos.return_value = mock_videos
        
        service.sources = [mock_source1]
        
        videos, source_name = await service.fetch_channel_videos_fallback("test_channel", 50)
        
        assert len(videos) == 1
        assert videos[0]["id"] == "vid1"
        assert source_name == "MockSource1"
        mock_source1.fetch_channel_videos.assert_called_once_with("test_channel", 50)
    
    @pytest.mark.asyncio
    async def test_fetch_channel_videos_fallback_second_source(self):
        """Testa fallback para segunda fonte."""
        service = HybridDataService()
        
        # Mock das fontes
        mock_source1 = AsyncMock()
        mock_source1.__class__.__name__ = "MockSource1"
        mock_source1.fetch_channel_videos.side_effect = Exception("Source 1 failed")
        
        mock_source2 = AsyncMock()
        mock_source2.__class__.__name__ = "MockSource2"
        mock_videos = [{"id": "vid2", "title": "Video 2"}]
        mock_source2.fetch_channel_videos.return_value = mock_videos
        
        service.sources = [mock_source1, mock_source2]
        
        videos, source_name = await service.fetch_channel_videos_fallback("test_channel", 50)
        
        assert len(videos) == 1
        assert videos[0]["id"] == "vid2"
        assert source_name == "MockSource2"
        mock_source1.fetch_channel_videos.assert_called_once()
        mock_source2.fetch_channel_videos.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_fetch_channel_videos_fallback_all_failed(self):
        """Testa fallback quando todas as fontes falham."""
        service = HybridDataService()
        
        # Mock das fontes falhando
        mock_source1 = AsyncMock()
        mock_source1.__class__.__name__ = "MockSource1"
        mock_source1.fetch_channel_videos.side_effect = Exception("Source 1 failed")
        
        mock_source2 = AsyncMock()
        mock_source2.__class__.__name__ = "MockSource2"
        mock_source2.fetch_channel_videos.side_effect = Exception("Source 2 failed")
        
        service.sources = [mock_source1, mock_source2]
        
        videos, source_name = await service.fetch_channel_videos_fallback("test_channel", 50)
        
        assert videos == []
        assert source_name == "none"
    
    @pytest.mark.asyncio
    async def test_fetch_video_metadata_fallback_success(self):
        """Testa fallback de metadados com sucesso."""
        service = HybridDataService()
        
        mock_source = AsyncMock()
        mock_source.__class__.__name__ = "MockSource"
        mock_metadata = {"id": "vid1", "title": "Video 1", "duration": 300}
        mock_source.fetch_video_metadata.return_value = mock_metadata
        
        service.sources = [mock_source]
        
        metadata, source_name = await service.fetch_video_metadata_fallback("vid1")
        
        assert metadata is not None
        assert metadata["id"] == "vid1"
        assert metadata["title"] == "Video 1"
        assert source_name == "MockSource"
    
    @pytest.mark.asyncio
    async def test_fetch_trending_videos_no_playwright(self):
        """Testa busca de trending sem Playwright."""
        service = HybridDataService()
        
        # Fonte que não é Playwright
        mock_source = AsyncMock()
        mock_source.__class__.__name__ = "MockSource"
        service.sources = [mock_source]
        
        videos = await service.fetch_trending_videos("US")
        
        assert videos == []
    
    @pytest.mark.asyncio
    @patch('yt_dlp.YoutubeDL')
    async def test_fetch_video_comments_success(self, mock_ydl_class):
        """Testa busca de comentários com sucesso."""
        service = HybridDataService()
        
        # Mock do yt-dlp
        mock_ydl = Mock()
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl
        
        mock_info = {
            'comments': [
                {
                    'id': 'comment1',
                    'text': 'Great video!',
                    'author': 'User1',
                    'timestamp': 1640995200,
                    'like_count': 10,
                    'reply_count': 2
                },
                {
                    'id': 'comment2',
                    'text': 'Nice content',
                    'author': 'User2',
                    'timestamp': 1640995300,
                    'like_count': 5,
                    'reply_count': 0
                }
            ]
        }
        mock_ydl.extract_info.return_value = mock_info
        
        comments = await service.fetch_video_comments("vid1", 100)
        
        assert len(comments) == 2
        assert comments[0]['id'] == 'comment1'
        assert comments[0]['text'] == 'Great video!'
        assert comments[0]['author'] == 'User1'
        assert comments[0]['like_count'] == 10
        assert comments[1]['text'] == 'Nice content'
    
    def test_get_source_status(self):
        """Testa obtenção de status das fontes."""
        service = HybridDataService()
        
        # Mock das fontes
        mock_youtube = Mock(spec=YouTubeAPISource)
        mock_ytdlp = Mock(spec=YTDLPSource)
        mock_playwright = Mock(spec=PlaywrightSource)
        
        service.sources = [mock_youtube, mock_ytdlp, mock_playwright]
        
        status = service.get_source_status()
        
        assert 'youtube_api' in status
        assert 'ytdlp' in status
        assert 'playwright' in status
        assert 'proxy_enabled' in status
        assert status['youtube_api'] is True
        assert status['ytdlp'] is True
        assert status['playwright'] is True
