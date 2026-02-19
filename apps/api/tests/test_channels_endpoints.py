"""Testes adicionais para endpoints de channels não cobertos."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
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


class TestChannelRanking:
    """Testes para endpoint de ranking."""
    
    @patch('app.api.channels.RankingService')
    def test_get_channel_ranking_success(self, mock_ranking_service_class, client):
        """Testa obtenção de ranking de canais."""
        mock_service = Mock()
        mock_service.get_channel_ranking.return_value = ([], 0)
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/ranking")
        
        assert response.status_code == 200
        data = response.json()
        assert "channels" in data
        assert "total" in data
    
    @patch('app.api.channels.RankingService')
    def test_get_channel_ranking_with_filters(self, mock_ranking_service_class, client):
        """Testa ranking com filtros."""
        mock_service = Mock()
        mock_service.get_channel_ranking.return_value = ([], 0)
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/ranking?category=Tech&min_subscribers=1000&sort_by=growth")
        
        assert response.status_code == 200
        data = response.json()
        assert "filters_applied" in data
    
    @patch('app.api.channels.RankingService')
    def test_get_channel_ranking_error(self, mock_ranking_service_class, client):
        """Testa tratamento de erro no ranking."""
        mock_service = Mock()
        mock_service.get_channel_ranking.side_effect = Exception("Database error")
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/ranking")
        
        assert response.status_code == 500


class TestChannelGrade:
    """Testes para endpoint de grade."""
    
    # Nota: Teste de grade removido - já coberto em test_api_channels_extended.py
    
    @patch('app.api.channels.ChannelService')
    def test_get_channel_grade_not_found(self, mock_channel_service_class, client):
        """Testa grade de canal inexistente."""
        mock_channel_service = Mock()
        mock_channel_service.get_channel.return_value = None
        mock_channel_service_class.return_value = mock_channel_service
        
        response = client.get("/api/channels/channel999/grade")
        
        assert response.status_code == 404
    
    @patch('app.api.channels.ChannelService')
    @patch('app.api.channels.RankingService')
    def test_get_channel_grade_error(self, mock_ranking_service_class, mock_channel_service_class, client):
        """Testa tratamento de erro na grade."""
        mock_channel = Mock()
        mock_channel.id = "channel123"
        
        mock_channel_service = Mock()
        mock_channel_service.get_channel.return_value = mock_channel
        mock_channel_service.get_growth_7d.return_value = None
        mock_channel_service_class.return_value = mock_channel_service
        
        mock_ranking_service = Mock()
        mock_ranking_service.calculate_channel_grade.side_effect = Exception("Error")
        mock_ranking_service_class.return_value = mock_ranking_service
        
        response = client.get("/api/channels/channel123/grade")
        
        assert response.status_code == 500


class TestSimilarChannels:
    """Testes para endpoint de canais similares."""
    
    @patch('app.api.channels.ChannelService')
    @patch('app.api.channels.RankingService')
    def test_get_similar_channels_success(self, mock_ranking_service_class, mock_channel_service_class, client):
        """Testa obtenção de canais similares."""
        mock_channel = Mock()
        mock_channel.id = "channel123"
        
        mock_channel_service = Mock()
        mock_channel_service.get_channel.return_value = mock_channel
        mock_channel_service_class.return_value = mock_channel_service
        
        mock_ranking_service = Mock()
        mock_ranking_service.get_similar_channels.return_value = []
        mock_ranking_service_class.return_value = mock_ranking_service
        
        response = client.get("/api/channels/channel123/similar?limit=10")
        
        assert response.status_code == 200
    
    @patch('app.api.channels.ChannelService')
    def test_get_similar_channels_not_found(self, mock_channel_service_class, client):
        """Testa canais similares de canal inexistente."""
        mock_channel_service = Mock()
        mock_channel_service.get_channel.return_value = None
        mock_channel_service_class.return_value = mock_channel_service
        
        response = client.get("/api/channels/channel999/similar")
        
        assert response.status_code == 404


class TestCompareChannels:
    """Testes para endpoint de comparação de canais."""
    
    @patch('app.api.channels.ChannelService')
    @patch('app.api.channels.RankingService')
    def test_compare_channels_success(self, mock_ranking_service_class, mock_channel_service_class, client):
        """Testa comparação de dois canais."""
        mock_channel1 = Mock()
        mock_channel1.id = "channel1"
        mock_channel1.title = "Channel 1"
        mock_channel1.sub_count = 10000
        mock_channel1.view_count = 1000000
        mock_channel1.video_count = 100
        mock_channel1.thumbnail_url = "http://example.com/thumb1.jpg"
        mock_channel1.last_updated = None
        
        mock_channel2 = Mock()
        mock_channel2.id = "channel2"
        mock_channel2.title = "Channel 2"
        mock_channel2.sub_count = 20000
        mock_channel2.view_count = 2000000
        mock_channel2.video_count = 200
        mock_channel2.thumbnail_url = "http://example.com/thumb2.jpg"
        mock_channel2.last_updated = None
        
        mock_channel_service = Mock()
        mock_channel_service.get_channel.side_effect = [mock_channel1, mock_channel2]
        mock_channel_service_class.return_value = mock_channel_service
        
        mock_ranking_service = Mock()
        mock_ranking_service.calculate_channel_grade.side_effect = [
            {"grade": "A", "score": 80.0},
            {"grade": "A+", "score": 90.0}
        ]
        mock_ranking_service._estimate_monthly_earnings.return_value = 1000.0
        mock_ranking_service_class.return_value = mock_ranking_service
        
        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")
        
        assert response.status_code == 200
        data = response.json()
        assert "channel1" in data
        assert "channel2" in data
        assert "comparison" in data
    
    @patch('app.api.channels.ChannelService')
    def test_compare_channels_not_found(self, mock_channel_service_class, client):
        """Testa comparação com canal inexistente."""
        mock_channel_service = Mock()
        mock_channel_service.get_channel.return_value = None
        mock_channel_service_class.return_value = mock_channel_service
        
        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")
        
        assert response.status_code == 404


class TestChannelAnalyze:
    """Testes para endpoint de análise de canal."""
    
    @patch('app.api.channels.get_channel_analytics_summary')
    @patch('app.api.channels.ChannelService')
    def test_analyze_channel_success(self, mock_channel_service_class, mock_analytics_func, client):
        """Testa análise de canal."""
        mock_channel = Mock()
        mock_channel.id = "channel123"
        mock_channel.title = "Test Channel"
        mock_channel.sub_count = 10000
        mock_channel.view_count = 1000000
        mock_channel.video_count = 100
        mock_channel.thumbnail_url = "http://example.com/thumb.jpg"
        mock_channel.avg_views_baseline = 1000
        mock_channel.last_updated = None
        
        mock_channel_service = Mock()
        mock_channel_service.list_by_user_id.return_value = [(mock_channel, "Tech")]
        mock_channel_service.get_growth_7d.return_value = (1000, 100)
        mock_channel_service_class.return_value = mock_channel_service
        
        mock_analytics_func.return_value = {
            "channelId": "channel123",
            "views": 1000000
        }
        
        response = client.get("/api/channels/channel123/analyze")
        
        assert response.status_code == 200
        data = response.json()
        assert "channel" in data
        assert "analytics" in data
    
    @patch('app.api.channels.ChannelService')
    def test_analyze_channel_not_found(self, mock_channel_service_class, client):
        """Testa análise de canal não rastreado."""
        mock_channel_service = Mock()
        mock_channel_service.list_by_user_id.return_value = []
        mock_channel_service_class.return_value = mock_channel_service
        
        response = client.get("/api/channels/channel999/analyze")
        
        assert response.status_code == 404


class TestAdditionalChannelEndpoints:
    """Testes para endpoints adicionais de channels."""
    
    @patch('app.api.channels.ChannelService')
    def test_remove_channel_success(self, mock_service_class, client):
        """Testa remoção de canal."""
        mock_service = Mock()
        mock_service.remove_channel = Mock()
        mock_service_class.return_value = mock_service
        
        response = client.delete("/api/channels/channel123")
        
        assert response.status_code == 204
    
    @patch('app.api.channels.ChannelService')
    def test_list_deleted_channels_success(self, mock_service_class, client):
        """Testa listagem de canais deletados."""
        mock_service = Mock()
        mock_service.list_deleted_channels.return_value = []
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels/deleted/list")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @patch('app.api.channels.ChannelService')
    def test_get_channel_growth_history_success(self, mock_service_class, client):
        """Testa obtenção de histórico de crescimento."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "channel123"
        mock_service.list_by_user_id.return_value = [(mock_channel, "Tech")]
        mock_service.get_growth_history.return_value = [
            {"date": "2024-01-01", "views": 1000, "subs": 100}
        ]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels/channel123/growth-history?days=30")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @patch('app.api.channels.ChannelService')
    def test_get_channel_growth_history_not_found(self, mock_service_class, client):
        """Testa histórico de canal não rastreado."""
        mock_service = Mock()
        mock_service.list_by_user_id.return_value = []
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels/channel999/growth-history")
        
        assert response.status_code == 404
    
    @patch('app.api.channels.ChannelService')
    def test_get_growth_rankings_success(self, mock_service_class, client):
        """Testa obtenção de rankings de crescimento."""
        mock_service = Mock()
        mock_service.get_growth_rankings.return_value = [
            {"channel_id": "UC123", "growth_7d": 1000}
        ]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels/rankings/growth?limit=10")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @patch('app.api.channels.settings')
    @patch('app.api.channels.ChannelService')
    def test_update_snapshots_job_success(self, mock_service_class, mock_settings, client):
        """Testa job de atualização de snapshots."""
        mock_settings.jobs_token = "test_token"
        mock_service = Mock()
        mock_service.update_all_snapshots.return_value = {"updated": 10}
        mock_service_class.return_value = mock_service
        
        response = client.post(
            "/api/channels/jobs/update-snapshots",
            headers={"X-Jobs-Token": "test_token"}
        )
        
        assert response.status_code == 200
    
    @patch('app.api.channels.settings')
    def test_update_snapshots_job_unauthorized(self, mock_settings, client):
        """Testa job sem token válido."""
        mock_settings.jobs_token = "test_token"
        
        response = client.post(
            "/api/channels/jobs/update-snapshots",
            headers={"X-Jobs-Token": "invalid_token"}
        )
        
        assert response.status_code == 401


class TestChannelAdditionalEndpoints:
    """Testes adicionais para endpoints de channels."""
    
    @patch('app.api.channels.ChannelService')
    def test_add_channel_success(self, mock_service_class, client):
        """Testa adição de canal."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_channel.title = "Test Channel"
        mock_channel.sub_count = 10000
        mock_channel.view_count = 100000
        mock_channel.video_count = 50
        mock_channel.thumbnail_url = "http://example.com/thumb.jpg"
        mock_channel.custom_url = "testchannel"
        mock_channel.last_updated = datetime.now()
        mock_channel.avg_views_baseline = 1000.0
        mock_service.add_channel.return_value = (mock_channel, "Tech")
        mock_service.get_growth_7d.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.post(
            "/api/channels",
            json={"channel_id": "UC123"}
        )
        
        assert response.status_code == 201
        data = response.json()
        assert "id" in data
    
    @patch('app.api.channels.ChannelService')
    def test_list_my_channels_success(self, mock_service_class, client):
        """Testa listagem de canais do usuário."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_channel.title = "Test Channel"
        mock_channel.sub_count = 10000
        mock_channel.view_count = 100000
        mock_channel.video_count = 50
        mock_channel.thumbnail_url = "http://example.com/thumb.jpg"
        mock_channel.custom_url = "testchannel"
        mock_channel.last_updated = datetime.now()
        mock_channel.avg_views_baseline = 1000.0
        mock_service.list_my_channels.return_value = [(mock_channel, "Tech")]
        mock_service.get_growth_7d.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @patch('app.api.channels.ChannelService')
    def test_update_channel_success(self, mock_service_class, client):
        """Testa atualização de canal."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_channel.title = "Updated Channel"
        mock_channel.sub_count = 10000
        mock_channel.view_count = 100000
        mock_channel.video_count = 50
        mock_channel.thumbnail_url = "http://example.com/thumb.jpg"
        mock_channel.custom_url = "testchannel"
        mock_channel.last_updated = datetime.now()
        mock_channel.avg_views_baseline = 1000.0
        mock_service.update_channel.return_value = (mock_channel, "Gaming")
        mock_service.get_growth_7d.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.patch(
            "/api/channels/UC123",
            json={"category": "Gaming"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
    
    @patch('app.api.channels.ChannelService')
    def test_refresh_channel_success(self, mock_service_class, client):
        """Testa atualização de metadados do canal."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_channel.title = "Refreshed Channel"
        mock_channel.sub_count = 15000
        mock_channel.view_count = 150000
        mock_channel.video_count = 60
        mock_channel.thumbnail_url = "http://example.com/new_thumb.jpg"
        mock_channel.custom_url = "testchannel"
        mock_channel.last_updated = datetime.now()
        mock_channel.avg_views_baseline = 1500.0
        mock_service.refresh_channel_metadata.return_value = (mock_channel, "Tech")
        mock_service.get_growth_7d.return_value = None
        mock_service_class.return_value = mock_service
        
        # Patch ChannelService no módulo channels
        with patch('app.api.channels.ChannelService', mock_service_class):
            response = client.patch("/api/channels/UC123/refresh")
            
            assert response.status_code == 200
            data = response.json()
            assert "id" in data
    
    @patch('app.api.channels.ChannelService')
    def test_delete_channel_success(self, mock_service_class, client):
        """Testa exclusão de canal."""
        mock_service = Mock()
        mock_service.delete_channel.return_value = True
        mock_service_class.return_value = mock_service
        
        response = client.delete("/api/channels/UC123")
        
        assert response.status_code == 204
    
    @patch('app.api.channels.ChannelService')
    def test_list_deleted_channels_success(self, mock_service_class, client):
        """Testa listagem de canais deletados."""
        mock_service = Mock()
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_channel.title = "Deleted Channel"
        mock_channel.sub_count = 10000
        mock_channel.view_count = 100000
        mock_channel.video_count = 50
        mock_channel.thumbnail_url = "http://example.com/thumb.jpg"
        mock_channel.custom_url = "testchannel"
        mock_channel.last_updated = datetime.now()
        mock_channel.avg_views_baseline = 1000.0
        mock_service.list_deleted_channels.return_value = [(mock_channel, "Tech")]
        mock_service.get_growth_7d.return_value = None
        mock_service_class.return_value = mock_service
        
        # Patch ChannelService no módulo channels
        with patch('app.api.channels.ChannelService', mock_service_class):
            response = client.get("/api/channels/deleted/list")
            
            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)
            if len(data) > 0:
                assert "id" in data[0]
    
    @patch('app.api.channels.ChannelService')
    def test_get_channel_growth_history_success(self, mock_service_class, client):
        """Testa obtenção de histórico de crescimento."""
        mock_service = Mock()
        from datetime import date
        mock_channel = Mock()
        mock_channel.id = "UC123"
        mock_service.list_by_user_id.return_value = [(mock_channel, "Tech")]
        mock_service.get_growth_history.return_value = [
            {
                "date": date.today().isoformat(),
                "sub_count": 10000,
                "view_count": 100000,
                "video_count": 50
            }
        ]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/channels/UC123/growth-history")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        if len(data) > 0:
            assert "date" in data[0]
            assert "view_count" in data[0]


class TestChannelRankingEndpoints:
    """Testes para endpoints de ranking de canais."""
    
    @patch('app.api.channels.RankingService')
    def test_get_channel_ranking_with_filters(self, mock_ranking_service_class, client):
        """Testa ranking com filtros."""
        mock_service = Mock()
        mock_service.get_channel_ranking.return_value = ([], 0)
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/ranking?min_subscribers=10000&max_subscribers=100000&category=Tech")
        
        assert response.status_code == 200
    
    @patch('app.api.channels.RankingService')
    def test_get_channel_ranking_with_pagination(self, mock_ranking_service_class, client):
        """Testa ranking com paginação."""
        mock_service = Mock()
        mock_service.get_channel_ranking.return_value = ([], 0)
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/ranking?page=2&page_size=20")
        
        assert response.status_code == 200


class TestChannelSimilarEndpoints:
    """Testes para endpoint de canais similares."""
    
    @patch('app.api.channels.RankingService')
    def test_get_similar_channels_with_limit(self, mock_ranking_service_class, client):
        """Testa obtenção de canais similares com limite customizado."""
        mock_service = Mock()
        mock_service.get_similar_channels.return_value = []
        mock_ranking_service_class.return_value = mock_service
        
        response = client.get("/api/channels/channel123/similar?limit=20")
        
        assert response.status_code == 200


class TestChannelCompareEndpoints:
    """Testes para endpoint de comparação de canais."""
    
    @patch('app.api.channels.RankingService')
    @patch('app.api.channels.ChannelService')
    def test_compare_channels_with_multiple_ids(self, mock_channel_service_class, mock_ranking_service_class, client):
        """Testa comparação de múltiplos canais."""
        mock_channel_service = Mock()
        mock_channel1 = Mock()
        mock_channel1.id = "channel1"
        mock_channel1.title = "Channel 1"
        mock_channel1.thumbnail_url = "http://example.com/thumb1.jpg"
        mock_channel1.sub_count = 10000
        mock_channel1.view_count = 100000
        mock_channel1.video_count = 50
        mock_channel1.last_updated = None
        mock_channel2 = Mock()
        mock_channel2.id = "channel2"
        mock_channel2.title = "Channel 2"
        mock_channel2.thumbnail_url = "http://example.com/thumb2.jpg"
        mock_channel2.sub_count = 20000
        mock_channel2.view_count = 200000
        mock_channel2.video_count = 100
        mock_channel2.last_updated = None
        mock_channel_service.get_channel.side_effect = [mock_channel1, mock_channel2]
        mock_channel_service_class.return_value = mock_channel_service
        
        mock_ranking_service = Mock()
        mock_ranking_service.calculate_channel_grade.return_value = {
            "grade": "A",
            "score": 85.0
        }
        mock_ranking_service._estimate_monthly_earnings.return_value = 100.0
        mock_ranking_service_class.return_value = mock_ranking_service
        
        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")
        
        assert response.status_code == 200
        data = response.json()
        assert "channel1" in data
        assert "channel2" in data
