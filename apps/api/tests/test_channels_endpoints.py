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

    @patch('app.api.channels.GetChannelRankingUseCase')
    def test_get_channel_ranking_success(self, mock_uc_class, client):
        """Testa obtenção de ranking de canais."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"channels": [], "total": 0, "has_more": False, "filters_applied": {}}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/ranking")

        assert response.status_code == 200
        data = response.json()
        assert "channels" in data
        assert "total" in data

    @patch('app.api.channels.GetChannelRankingUseCase')
    def test_get_channel_ranking_with_filters(self, mock_uc_class, client):
        """Testa ranking com filtros."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"channels": [], "total": 0, "has_more": False, "filters_applied": {"category": "Tech"}}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/ranking?category=Tech&min_subscribers=1000&sort_by=growth")

        assert response.status_code == 200
        data = response.json()
        assert "filters_applied" in data

    @patch('app.api.channels.GetChannelRankingUseCase')
    def test_get_channel_ranking_error(self, mock_uc_class, client):
        """Testa tratamento de erro no ranking."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = Exception("Database error")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/ranking")

        assert response.status_code == 500


class TestChannelGrade:
    """Testes para endpoint de grade."""

    @patch('app.api.channels.GetChannelGradeUseCase')
    def test_get_channel_grade_not_found(self, mock_uc_class, client):
        """Testa grade de canal inexistente."""
        from app.shared.exceptions import ChannelNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel999/grade")

        assert response.status_code == 404

    @patch('app.api.channels.GetChannelGradeUseCase')
    def test_get_channel_grade_error(self, mock_uc_class, client):
        """Testa tratamento de erro na grade."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = Exception("Error")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel123/grade")

        assert response.status_code == 500


class TestSimilarChannels:
    """Testes para endpoint de canais similares."""

    @patch('app.api.channels.GetSimilarChannelsUseCase')
    def test_get_similar_channels_success(self, mock_uc_class, client):
        """Testa obtenção de canais similares."""
        mock_uc = Mock()
        mock_uc.execute.return_value = []
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel123/similar?limit=10")

        assert response.status_code == 200

    @patch('app.api.channels.GetSimilarChannelsUseCase')
    def test_get_similar_channels_not_found(self, mock_uc_class, client):
        """Testa canais similares de canal inexistente."""
        from app.shared.exceptions import ChannelNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel999/similar")

        assert response.status_code == 404


class TestCompareChannels:
    """Testes para endpoint de comparação de canais."""

    @patch('app.api.channels.CompareChannelsUseCase')
    def test_compare_channels_success(self, mock_uc_class, client):
        """Testa comparação de dois canais."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "channel1": {"channel_id": "channel1", "title": "Channel 1", "sub_count": 10000, "view_count": 100000, "video_count": 100, "thumbnail_url": "", "category": None, "grade": "A", "global_rank": 0, "category_rank": None, "country_rank": None, "growth_7d": 0.0, "growth_30d": 0.0, "estimated_monthly_earnings": 100.0, "created_at": ""},
            "channel2": {"channel_id": "channel2", "title": "Channel 2", "sub_count": 20000, "view_count": 200000, "video_count": 200, "thumbnail_url": "", "category": None, "grade": "A+", "global_rank": 0, "category_rank": None, "country_rank": None, "growth_7d": 0.0, "growth_30d": 0.0, "estimated_monthly_earnings": 200.0, "created_at": ""},
            "comparison": {"winner_subscribers": "channel2"},
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")

        assert response.status_code == 200
        data = response.json()
        assert "channel1" in data
        assert "channel2" in data
        assert "comparison" in data

    @patch('app.api.channels.CompareChannelsUseCase')
    def test_compare_channels_not_found(self, mock_uc_class, client):
        """Testa comparação com canal inexistente."""
        from app.shared.exceptions import ChannelNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ChannelNotFoundError("Um ou ambos os canais não encontrados")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")

        assert response.status_code == 404


class TestChannelAnalyze:
    """Testes para endpoint de análise de canal."""

    @patch('app.api.channels.GetChannelAnalysisUseCase')
    def test_analyze_channel_success(self, mock_uc_class, client):
        """Testa análise de canal."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "channel": {"id": "channel123", "title": "Test Channel"},
            "analytics": {"channelId": "channel123", "views": 1000000},
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel123/analyze")

        assert response.status_code == 200
        data = response.json()
        assert "channel" in data
        assert "analytics" in data

    @patch('app.api.channels.GetChannelAnalysisUseCase')
    def test_analyze_channel_not_found(self, mock_uc_class, client):
        """Testa análise de canal não rastreado."""
        from app.shared.exceptions import ChannelNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel999/analyze")

        assert response.status_code == 404


class TestAdditionalChannelEndpoints:
    """Testes para endpoints adicionais de channels."""

    @patch('app.api.channels.RemoveChannelUseCase')
    def test_remove_channel_success(self, mock_uc_class, client):
        """Testa remoção de canal."""
        mock_uc = Mock()
        mock_uc.execute.return_value = None
        mock_uc_class.return_value = mock_uc

        response = client.delete("/api/channels/channel123")

        assert response.status_code == 204

    @patch('app.api.channels.ListDeletedChannelsUseCase')
    def test_list_deleted_channels_success(self, mock_uc_class, client):
        """Testa listagem de canais deletados."""
        mock_uc = Mock()
        mock_uc.execute.return_value = []
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/deleted/list")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @patch('app.api.channels.GetChannelGrowthHistoryUseCase')
    def test_get_channel_growth_history_success(self, mock_uc_class, client):
        """Testa obtenção de histórico de crescimento."""
        mock_uc = Mock()
        mock_uc.execute.return_value = [
            {"date": "2024-01-01", "views": 1000, "subs": 100}
        ]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel123/growth-history?days=30")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @patch('app.api.channels.GetChannelGrowthHistoryUseCase')
    def test_get_channel_growth_history_not_found(self, mock_uc_class, client):
        """Testa histórico de canal não rastreado."""
        from app.shared.exceptions import ChannelNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel999/growth-history")

        assert response.status_code == 404

    @patch('app.api.channels.GetGrowthRankingsUseCase')
    def test_get_growth_rankings_success(self, mock_uc_class, client):
        """Testa obtenção de rankings de crescimento."""
        mock_uc = Mock()
        mock_uc.execute.return_value = [
            {"channel_id": "UC123", "growth_7d": 1000}
        ]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/rankings/growth?limit=10")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @patch('app.api.channels.settings')
    @patch('app.api.channels.RunUpdateAllSnapshotsUseCase')
    def test_update_snapshots_job_success(self, mock_uc_class, mock_settings, client):
        """Testa job de atualização de snapshots."""
        mock_settings.jobs_token = "test_token"
        mock_uc = Mock()
        mock_uc.execute.return_value = {"updated": 10}
        mock_uc_class.return_value = mock_uc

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

    @patch('app.api.channels.settings')
    @patch('app.api.channels.RunRefreshDiscoveryCacheUseCase')
    def test_refresh_discovery_cache_job_success(self, mock_uc_class, mock_settings, client):
        """Testa job de refresco do discovery cache."""
        mock_settings.jobs_token = "test_token"
        mock_uc = Mock()
        mock_uc.execute.return_value = {"ok": True, "purged": 0, "videos_refreshed": 3, "channels_baseline_updated": 1, "errors": []}
        mock_uc_class.return_value = mock_uc

        response = client.post(
            "/api/channels/jobs/refresh-discovery-cache",
            headers={"X-Jobs-Token": "test_token"},
        )

        assert response.status_code == 200
        assert response.json()["ok"] is True

    @patch('app.api.channels.settings')
    @patch('app.api.channels.RunWarmDiscoveryCacheRegionsUseCase')
    def test_warm_discovery_cache_job_success(self, mock_uc_class, mock_settings, client):
        mock_settings.jobs_token = "test_token"
        mock_uc = Mock()
        mock_uc.execute.return_value = {"ok": True, "regions_attempted": 90, "videos_returned_live": 120, "errors": []}
        mock_uc_class.return_value = mock_uc

        response = client.post(
            "/api/channels/jobs/warm-discovery-cache",
            headers={"X-Jobs-Token": "test_token"},
        )

        assert response.status_code == 200
        assert response.json()["ok"] is True

    @patch('app.api.channels.settings')
    @patch('app.api.channels.RunSeedDiscoveryPopularQueriesUseCase')
    def test_seed_discovery_popular_queries_job_success(self, mock_uc_class, mock_settings, client):
        mock_settings.jobs_token = "test_token"
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "ok": True,
            "queries_used": 5,
            "calls": 75,
            "videos_returned_live": 200,
            "errors": [],
        }
        mock_uc_class.return_value = mock_uc

        response = client.post(
            "/api/channels/jobs/seed-discovery-popular-queries",
            headers={"X-Jobs-Token": "test_token"},
        )

        assert response.status_code == 200
        assert response.json()["ok"] is True

    @patch('app.api.channels.settings')
    def test_refresh_discovery_cache_job_unauthorized(self, mock_settings, client):
        """Testa job discovery sem token válido."""
        mock_settings.jobs_token = "test_token"

        response = client.post(
            "/api/channels/jobs/refresh-discovery-cache",
            headers={"X-Jobs-Token": "wrong"},
        )

        assert response.status_code == 401


def _channel_response_dict():
    return {
        "id": "UC123",
        "user_id": "00000000-0000-0000-0000-000000000000",
        "title": "Test Channel",
        "thumbnail_url": "http://example.com/thumb.jpg",
        "custom_url": "testchannel",
        "sub_count": 10000,
        "view_count": 100000,
        "video_count": 50,
        "avg_views_baseline": 1000.0,
        "category": "Tech",
        "last_updated": datetime.now().isoformat(),
        "views_gained_7d": None,
        "subscribers_gained_7d": None,
        "estimated_earnings_min_usd": None,
        "estimated_earnings_max_usd": None,
    }


class TestChannelAdditionalEndpoints:
    """Testes adicionais para endpoints de channels."""

    @patch('app.api.channels.AddChannelUseCase')
    def test_add_channel_success(self, mock_uc_class, client):
        """Testa adição de canal."""
        mock_uc = Mock()
        mock_uc.execute.return_value = _channel_response_dict()
        mock_uc_class.return_value = mock_uc

        response = client.post(
            "/api/channels",
            json={"channel_id": "UC123"}
        )

        assert response.status_code == 201
        data = response.json()
        assert "id" in data

    @patch('app.api.channels.ListMyChannelsUseCase')
    def test_list_my_channels_success(self, mock_uc_class, client):
        """Testa listagem de canais do usuário (resposta paginada)."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "items": [_channel_response_dict()],
            "total": 1,
            "limit": 1,
            "offset": 0,
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert isinstance(data["items"], list)
        assert data["total"] == 1

    @patch('app.api.channels.UpdateChannelUseCase')
    def test_update_channel_success(self, mock_uc_class, client):
        """Testa atualização de canal."""
        d = _channel_response_dict()
        d["title"] = "Updated Channel"
        d["category"] = "Gaming"
        mock_uc = Mock()
        mock_uc.execute.return_value = d
        mock_uc_class.return_value = mock_uc

        response = client.patch(
            "/api/channels/UC123",
            json={"category": "Gaming"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "id" in data

    @patch('app.api.channels.RefreshChannelUseCase')
    def test_refresh_channel_success(self, mock_uc_class, client):
        """Testa atualização de metadados do canal."""
        d = _channel_response_dict()
        d["title"] = "Refreshed Channel"
        d["sub_count"] = 15000
        d["view_count"] = 150000
        d["video_count"] = 60
        d["avg_views_baseline"] = 1500.0
        mock_uc = Mock()
        mock_uc.execute.return_value = d
        mock_uc_class.return_value = mock_uc

        response = client.patch("/api/channels/UC123/refresh")

        assert response.status_code == 200
        data = response.json()
        assert "id" in data

    @patch('app.api.channels.RemoveChannelUseCase')
    def test_delete_channel_success(self, mock_uc_class, client):
        """Testa exclusão de canal."""
        mock_uc = Mock()
        mock_uc.execute.return_value = None
        mock_uc_class.return_value = mock_uc

        response = client.delete("/api/channels/UC123")

        assert response.status_code == 204

    @patch('app.api.channels.ListDeletedChannelsUseCase')
    def test_list_deleted_channels_success(self, mock_uc_class, client):
        """Testa listagem de canais deletados."""
        mock_uc = Mock()
        mock_uc.execute.return_value = [_channel_response_dict()]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/deleted/list")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        if len(data) > 0:
            assert "id" in data[0]

    @patch('app.api.channels.GetChannelGrowthHistoryUseCase')
    def test_get_channel_growth_history_success(self, mock_uc_class, client):
        """Testa obtenção de histórico de crescimento."""
        from datetime import date
        mock_uc = Mock()
        mock_uc.execute.return_value = [
            {
                "date": date.today().isoformat(),
                "sub_count": 10000,
                "view_count": 100000,
                "video_count": 50
            }
        ]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/UC123/growth-history")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        if len(data) > 0:
            assert "date" in data[0]
            assert "view_count" in data[0]


class TestChannelRankingEndpoints:
    """Testes para endpoints de ranking de canais."""

    @patch('app.api.channels.GetChannelRankingUseCase')
    def test_get_channel_ranking_with_filters(self, mock_uc_class, client):
        """Testa ranking com filtros."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"channels": [], "total": 0, "has_more": False, "filters_applied": {}}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/ranking?min_subscribers=10000&max_subscribers=100000&category=Tech")

        assert response.status_code == 200

    @patch('app.api.channels.GetChannelRankingUseCase')
    def test_get_channel_ranking_with_pagination(self, mock_uc_class, client):
        """Testa ranking com paginação."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"channels": [], "total": 0, "has_more": False, "filters_applied": {}}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/ranking?limit=20&offset=20")

        assert response.status_code == 200


class TestChannelSimilarEndpoints:
    """Testes para endpoint de canais similares."""

    @patch('app.api.channels.GetSimilarChannelsUseCase')
    def test_get_similar_channels_with_limit(self, mock_uc_class, client):
        """Testa obtenção de canais similares com limite customizado."""
        mock_uc = Mock()
        mock_uc.execute.return_value = []
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/channel123/similar?limit=20")

        assert response.status_code == 200


class TestChannelCompareEndpoints:
    """Testes para endpoint de comparação de canais."""

    @patch('app.api.channels.CompareChannelsUseCase')
    def test_compare_channels_with_multiple_ids(self, mock_uc_class, client):
        """Testa comparação de múltiplos canais."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "channel1": {"channel_id": "channel1", "title": "Channel 1", "sub_count": 10000, "view_count": 100000, "video_count": 50, "thumbnail_url": "", "category": None, "grade": "A", "global_rank": 0, "category_rank": None, "country_rank": None, "growth_7d": 0.0, "growth_30d": 0.0, "estimated_monthly_earnings": 100.0, "created_at": ""},
            "channel2": {"channel_id": "channel2", "title": "Channel 2", "sub_count": 20000, "view_count": 200000, "video_count": 100, "thumbnail_url": "", "category": None, "grade": "A", "global_rank": 0, "category_rank": None, "country_rank": None, "growth_7d": 0.0, "growth_30d": 0.0, "estimated_monthly_earnings": 200.0, "created_at": ""},
            "comparison": {},
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/channels/compare?channel1=channel1&channel2=channel2")

        assert response.status_code == 200
        data = response.json()
        assert "channel1" in data
        assert "channel2" in data


class TestChannelModelStrategy:
    """Testes para POST /api/channels/model/strategy — gera 3 títulos que misturam os pilares."""

    @pytest.fixture
    def client_creator(self):
        """Cliente com usuário plano Creator (pode usar model/strategy)."""
        from app.models.user import UserRole
        u = User(
            id=uuid.uuid4(),
            email="creator@example.com",
            role=UserRole.USER,
            subscription_plan="creator",
        )
        app.dependency_overrides[get_current_user] = lambda: u
        mock_db = Mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        yield TestClient(app)
        app.dependency_overrides.clear()

    def test_model_strategy_402_without_creator_plan(self, client):
        """Sem plano Creator/Pro retorna 402."""
        response = client.post(
            "/api/channels/model/strategy",
            json={
                "channel_title": "Erick Wendel",
                "pillar_labels": ["Opentelemetry", "Prática", "Monitore"],
            },
        )
        assert response.status_code == 402
        data = response.json()
        assert "detail" in data

    @patch("app.api.channels.get_llm_service")
    def test_model_strategy_200_returns_parsed_titles(self, mock_get_llm, client_creator):
        """Com plano Creator e LLM retornando lista numerada, retorna 3 títulos parseados."""
        mock_llm = MagicMock()
        mock_llm.generate_content.return_value = {
            "content": "1. Como usar Opentelemetry na prática: tutorial completo\n"
            "2. Monitoramento e prática em produção\n"
            "3. Monitore sua stack com Opentelemetry",
        }
        mock_get_llm.return_value = mock_llm

        response = client_creator.post(
            "/api/channels/model/strategy",
            json={
                "channel_title": "Erick Wendel",
                "pillar_labels": ["Opentelemetry", "Prática", "Monitore"],
            },
        )

        assert response.status_code == 200, response.text
        data = response.json()
        assert "suggested_strategy_titles" in data
        titles = data["suggested_strategy_titles"]
        assert len(titles) == 3
        assert "Opentelemetry" in titles[0] or "prática" in titles[0].lower()
        assert isinstance(titles[1], str)
        assert isinstance(titles[2], str)

    @patch("app.api.channels.get_llm_service")
    def test_model_strategy_503_when_llm_not_configured(self, mock_get_llm, client_creator):
        """Se o LLM não estiver configurado, retorna 503 com mensagem clara."""
        mock_llm = MagicMock()
        mock_llm.generate_content.side_effect = ValueError("No LLM configuration found for user")
        mock_get_llm.return_value = mock_llm

        response = client_creator.post(
            "/api/channels/model/strategy",
            json={
                "channel_title": "Erick Wendel",
                "pillar_labels": ["Opentelemetry", "Prática"],
            },
        )

        assert response.status_code == 503
        data = response.json()
        assert "detail" in data
        assert "LLM" in str(data["detail"]).lower() or "config" in str(data["detail"]).lower()
