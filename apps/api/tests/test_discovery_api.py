"""Testes para endpoints de discovery."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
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


class TestSearchChannels:
    """Testes para endpoint de busca de canais."""

    @pytest.mark.asyncio
    @patch('app.api.discovery.SearchChannelsUseCase')
    async def test_search_channels_success(self, mock_uc_class, client):
        """Testa busca de canais com sucesso."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(return_value=[
            {"channel_id": "UC123", "title": "Test Channel", "subscriber_count": 50000, "video_count": 100}
        ])
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/search?q=technology&min_subscribers=10000")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        if len(data) > 0:
            assert "channel_id" in data[0]

    @pytest.mark.asyncio
    @patch('app.api.discovery.SearchChannelsUseCase')
    async def test_search_channels_no_api_key(self, mock_uc_class, client):
        """Testa busca sem API key."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=ValueError("API key não configurada"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/search?q=technology")

        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch('app.api.discovery.SearchChannelsUseCase')
    async def test_search_channels_error(self, mock_uc_class, client):
        """Testa tratamento de erro na busca."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=Exception("API error"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/search?q=technology")

        assert response.status_code == 500


class TestTrendingChannels:
    """Testes para endpoint de canais em alta."""

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetTrendingChannelsUseCase')
    async def test_get_trending_success(self, mock_uc_class, client):
        """Testa obtenção de canais em alta."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(return_value=[
            {"channel_id": "UC456", "title": "Trending Channel", "subscriber_count": 100000}
        ])
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/trending?country=BR")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetTrendingChannelsUseCase')
    async def test_get_trending_no_api_key(self, mock_uc_class, client):
        """Testa trending sem API key."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=ValueError("API key não configurada"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/trending")

        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetTrendingChannelsUseCase')
    async def test_get_trending_error(self, mock_uc_class, client):
        """Testa tratamento de erro no trending."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=Exception("API error"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/trending")

        assert response.status_code == 500


class TestAnalyzeChannel:
    """Testes para endpoint de análise de canal."""

    @pytest.mark.asyncio
    @patch('app.api.discovery.AnalyzeChannelUseCase')
    async def test_analyze_channel_success(self, mock_uc_class, client):
        """Testa análise de canal com sucesso."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(return_value={
            "channel_id": "UC789",
            "performance_score": 85.5,
            "metrics": {}
        })
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/analyze/UC789")

        assert response.status_code == 200
        data = response.json()
        assert "channel_id" in data

    @pytest.mark.asyncio
    @patch('app.api.discovery.AnalyzeChannelUseCase')
    async def test_analyze_channel_not_found(self, mock_uc_class, client):
        """Testa análise de canal inexistente."""
        from app.shared.exceptions import ResourceNotFoundError
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=ResourceNotFoundError("Canal não encontrado"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/analyze/UC999")

        assert response.status_code == 404

    @pytest.mark.asyncio
    @patch('app.api.discovery.AnalyzeChannelUseCase')
    async def test_analyze_channel_no_api_key(self, mock_uc_class, client):
        """Testa análise sem API key."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=ValueError("API key não configurada"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/analyze/UC789")

        assert response.status_code == 400

    @pytest.mark.asyncio
    @patch('app.api.discovery.AnalyzeChannelUseCase')
    async def test_analyze_channel_error(self, mock_uc_class, client):
        """Testa tratamento de erro na análise."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=Exception("API error"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/analyze/UC789")

        assert response.status_code == 500


class TestPopularNiches:
    """Testes para endpoint de nichos populares."""
    
    def test_get_popular_niches_success(self, client):
        """Testa obtenção de nichos populares."""
        response = client.get("/api/discovery/niches?country=BR")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert "id" in data[0]
        assert "name" in data[0]


class TestChannelRecommendations:
    """Testes para endpoint de recomendações de canais."""

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetChannelRecommendationsUseCase')
    async def test_get_recommendations_success(self, mock_uc_class, client):
        """Testa obtenção de recomendações."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(return_value=[
            {"channel_id": "UC111", "title": "Channel 1", "recommendation_score": 85.0},
            {"channel_id": "UC222", "title": "Channel 2", "recommendation_score": 70.0},
        ])
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/recommendations?niche=technology&min_subscribers=10000")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 10
        if len(data) > 0:
            assert "recommendation_score" in data[0]

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetChannelRecommendationsUseCase')
    async def test_get_recommendations_no_api_key(self, mock_uc_class, client):
        """Testa recomendações sem API key."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=ValueError("API key não configurada"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/recommendations?niche=technology")

        assert response.status_code in [400, 500]

    @pytest.mark.asyncio
    @patch('app.api.discovery.GetChannelRecommendationsUseCase')
    async def test_get_recommendations_error(self, mock_uc_class, client):
        """Testa tratamento de erro nas recomendações."""
        mock_uc = Mock()
        mock_uc.execute = AsyncMock(side_effect=Exception("API error"))
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/recommendations?niche=technology")

        assert response.status_code == 500


class TestDiscoveryTopOutliersFeed:
    """GET /api/discovery/top-outliers (índice persistido)."""

    @patch("app.api.discovery.GetDiscoveryFeedUseCase")
    def test_top_outliers_returns_json(self, mock_uc_class, client):
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "items": [
                {
                    "video_id": "abc123",
                    "title": "Test",
                    "thumbnail": "https://example.com/t.jpg",
                    "channel_id": "UCx",
                    "channel": "Ch",
                    "stats": {
                        "views": 100000,
                        "z_score": 2.5,
                        "performance_multiplier": 12.0,
                        "is_explosive": False,
                    },
                    "channel_baseline": {
                        "mean_view_count": 5000.0,
                        "std_view_count": 1200.0,
                        "sample_n": 5,
                    },
                }
            ],
            "meta": {
                "min_z_score": 2.0,
                "days_ago": 2.0,
                "count": 1,
                "offset": 0,
                "limit": 10,
                "has_more": False,
            },
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/discovery/top-outliers?min_z_score=2&days_ago=2&limit=10&offset=20")

        assert response.status_code == 200
        data = response.json()
        assert data["meta"]["count"] == 1
        assert data["meta"]["offset"] == 0
        assert data["meta"]["limit"] == 10
        assert data["meta"]["has_more"] is False
        assert data["items"][0]["video_id"] == "abc123"
        assert data["items"][0]["stats"]["z_score"] == 2.5
        assert data["items"][0]["channel_baseline"]["sample_n"] == 5
        mock_uc.execute.assert_called_once()
        call_kw = mock_uc.execute.call_args.kwargs
        assert call_kw.get("offset") == 20


class TestDiscoveryIndexCountryCounts:
    """GET /api/discovery/index-country-counts."""

    @patch("app.api.discovery.YoutubeVideoDiscoveryCacheRepository")
    def test_index_country_counts_returns_totals(self, mock_repo_class, client):
        mock_repo = Mock()
        mock_repo.count_index_by_country.return_value = (3284, {"US": 450, "BR": 890})
        mock_repo_class.return_value = mock_repo

        response = client.get("/api/discovery/index-country-counts")

        assert response.status_code == 200
        data = response.json()
        assert data["total_indexed"] == 3284
        assert data["by_country"]["US"] == 450
        assert data["by_country"]["BR"] == 890
