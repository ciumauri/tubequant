"""Testes unitários do RankingService."""
from uuid import uuid4
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from sqlalchemy.orm import Session

from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole
from app.services.ranking_service import RankingService


@pytest.fixture
def mock_db():
    """Mock do banco de dados para testes."""
    return Mock(spec=Session)


@pytest.fixture
def sample_channel():
    """Canal de exemplo para testes."""
    return Channel(
        id="UCtest123456789",
        title="Test Channel",
        thumbnail_url="https://example.com/thumb.jpg",
        sub_count=10000,
        view_count=1000000,
        video_count=100,
        last_updated="2024-01-01T00:00:00Z"
    )


@pytest.fixture
def ranking_service(mock_db):
    """Instância do RankingService com mock DB."""
    return RankingService(mock_db)


class TestRankingService:
    """Testes do RankingService."""

    def test_calculate_channel_grade_perfect_score(self, sample_channel):
        """Testa cálculo de nota A+ para canal perfeito."""
        service = RankingService(Mock())
        
        # Canal com métricas perfeitas
        channel = Channel(
            id="UCperfect",
            title="Perfect Channel",
            sub_count=1000000,
            view_count=100000000,
            video_count=1000,
            last_updated="2024-01-01T00:00:00Z"
        )
        
        # Mock para snapshots com crescimento positivo
        with patch.object(service, '_get_growth_metrics') as mock_growth:
            mock_growth.return_value = (15.5, 120.3)  # growth_7d, growth_30d
            
            grade_data = service.calculate_channel_grade(channel, 15.5, 120.3)
            
            assert grade_data["grade"] in ["A+", "A"]
            assert grade_data["score"] >= 10
            assert "factors" in grade_data
            assert "explanation" in grade_data

    def test_calculate_channel_grade_low_score(self, sample_channel):
        """Testa cálculo de nota F para canal com métricas ruins."""
        service = RankingService(Mock())
        
        # Canal com métricas ruins
        channel = Channel(
            id="UCbad",
            title="Bad Channel",
            sub_count=100,
            view_count=1000,
            video_count=5,
            last_updated="2024-01-01T00:00:00Z"
        )
        
        grade_data = service.calculate_channel_grade(channel, -5.2, -15.8)
        
        assert grade_data["grade"] in ["D", "F"]
        assert grade_data["score"] <= 3
        assert "factors" in grade_data
        assert "explanation" in grade_data

    def test_get_channel_ranking_with_filters(self, ranking_service, mock_db):
        """Testa busca de ranking com filtros."""
        # Mock da query
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        
        # Mock do join e filter
        mock_query.join.return_value = mock_query
        mock_query.filter.return_value = mock_query
        
        # Mock da ordenação
        mock_query.order_by.return_value = mock_query
        
        # Mock da contagem
        mock_query.count.return_value = 10
        
        # Mock dos resultados
        mock_result = Mock()
        mock_result.id = "UCtest123"
        mock_result.title = "Test Channel"
        mock_result.thumbnail_url = "https://example.com/thumb.jpg"
        mock_result.sub_count = 10000
        mock_result.view_count = 1000000
        mock_result.video_count = 100
        mock_result.last_updated = "2024-01-01T00:00:00Z"
        mock_result.category = "Tecnologia"
        mock_result.global_rank = 1
        
        mock_query.limit.return_value.offset.return_value.all.return_value = [mock_result]
        
        # Mock do _get_growth_metrics
        with patch.object(ranking_service, '_get_growth_metrics') as mock_growth:
            mock_growth.return_value = (10.5, 25.3)
            
            channels, total = ranking_service.get_channel_ranking(
                limit=50,
                offset=0,
                category="Tecnologia",
                sort_by="subscribers",
                order="desc"
            )
            
            assert len(channels) == 1
            assert total == 10
            assert channels[0]["channel_id"] == "UCtest123"
            assert channels[0]["title"] == "Test Channel"
            assert channels[0]["category"] == "Tecnologia"
            assert channels[0]["growth_7d"] == 10.5
            assert channels[0]["growth_30d"] == 25.3

    def test_get_similar_channels(self, ranking_service, mock_db):
        """Testa busca de canais similares."""
        # Canal alvo
        target_channel = Channel(
            id="UCtarget123",
            title="Target Channel",
            sub_count=10000,
            view_count=1000000,
            video_count=100
        )
        
        # Mock da query principal
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = []
        
        # Mock da query do UserChannel
        mock_uc_query = Mock()
        mock_db.query.return_value = mock_uc_query
        mock_uc_query.filter.return_value.first.return_value = Mock(category="Tecnologia")
        
        # Mock do _get_growth_metrics
        with patch.object(ranking_service, '_get_growth_metrics') as mock_growth:
            mock_growth.return_value = (8.2, 15.7)
            
            similar = ranking_service.get_similar_channels("UCtarget123", limit=5)
            
            assert isinstance(similar, list)

    def test_estimate_monthly_earnings(self, ranking_service):
        """Testa estimativa de ganhos mensais."""
        # Teste com valores normais
        earnings = ranking_service._estimate_monthly_earnings(1000000, 100)
        assert earnings is not None
        assert isinstance(earnings, float)
        assert earnings > 0
        
        # Teste com valores zero
        earnings_zero = ranking_service._estimate_monthly_earnings(0, 0)
        assert earnings_zero is None
        
        # Teste com valores None
        earnings_none = ranking_service._estimate_monthly_earnings(None, 100)
        assert earnings_none is None

    def test_get_growth_metrics(self, ranking_service, mock_db):
        """Testa cálculo de métricas de crescimento."""
        # Mock das queries
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.first.return_value = Mock(subscribers=9000)  # 7 dias atrás
        
        mock_query2 = Mock()
        mock_db.query.return_value = mock_query2
        mock_query2.filter.return_value = mock_query2
        mock_query2.order_by.return_value = mock_query2
        mock_query2.first.return_value = Mock(subscribers=8000)  # 30 dias atrás
        
        growth_7d, growth_30d = ranking_service._get_growth_metrics("UCtest123")
        
        # Cálculo: ((10000 - 9000) / 9000) * 100 = 11.11%
        assert abs(growth_7d - 11.11) < 0.1
        
        # Cálculo: ((10000 - 8000) / 8000) * 100 = 25.0%
        assert abs(growth_30d - 25.0) < 0.1

    def test_generate_grade_explanation(self, ranking_service):
        """Testa geração de explicação da nota."""
        factors = {
            "growth": {"score": 3, "weight": 0.3, "description": "Crescimento forte"},
            "engagement": {"score": 2, "weight": 0.25, "description": "Engajamento bom"},
            "consistency": {"score": 4, "weight": 0.25, "description": "Consistência excelente"},
            "quality": {"score": 3, "weight": 0.2, "description": "Qualidade boa"}
        }
        
        explanation = ranking_service._generate_grade_explanation(factors, 8.5, "A")
        
        assert "A" in explanation
        assert "8.5" in explanation
        assert "Crescimento forte" in explanation
        assert "Engajamento bom" in explanation
