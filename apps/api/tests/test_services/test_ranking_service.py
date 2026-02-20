"""Testes unitários do RankingService."""

from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock, patch
from uuid import uuid4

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
        last_updated="2024-01-01T00:00:00Z",
    )


@pytest.fixture
def ranking_service(mock_db):
    """Instância do RankingService com mock DB."""
    return RankingService(mock_db)


class TestRankingService:
    """Testes do RankingService."""

    def test_calculate_channel_grade_perfect_score(self, sample_channel):
        """Testa cálculo de nota para canal com métricas altas e crescimento positivo."""
        service = RankingService(Mock())

        channel = Channel(
            id="UCperfect",
            title="Perfect Channel",
            sub_count=1000000,
            view_count=100000000,
            video_count=1000,
            last_updated="2024-01-01T00:00:00Z",
        )

        grade_data = service.calculate_channel_grade(channel, growth_7d=15.5, growth_30d=120.3)

        valid_grades = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"]
        assert grade_data["grade"] in valid_grades
        assert 0 <= grade_data["score"] <= 100
        assert "factors" in grade_data
        assert "explanation" in grade_data

    def test_calculate_channel_grade_low_score(self, sample_channel):
        """Testa cálculo de nota baixa para canal com métricas ruins."""
        service = RankingService(Mock())

        channel = Channel(
            id="UCbad",
            title="Bad Channel",
            sub_count=100,
            view_count=1000,
            video_count=5,
            last_updated="2024-01-01T00:00:00Z",
        )

        grade_data = service.calculate_channel_grade(channel, growth_7d=-5.2, growth_30d=-15.8)

        assert grade_data["grade"] in ["D", "D-", "F"]
        assert grade_data["score"] <= 50
        assert "factors" in grade_data
        assert "explanation" in grade_data

    def test_get_channel_ranking_with_filters(self, ranking_service, mock_db):
        """Testa busca de ranking com filtros."""
        mock_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.join.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.count.return_value = 10

        mock_result = Mock()
        mock_result.id = "UCtest123"
        mock_result.title = "Test Channel"
        mock_result.thumbnail_url = "https://example.com/thumb.jpg"
        mock_result.sub_count = 10000
        mock_result.view_count = 1000000
        mock_result.video_count = 100
        mock_result.last_updated = datetime(2024, 1, 1)
        mock_result.category = "Tecnologia"
        mock_result.global_rank = 1

        mock_query.offset.return_value.limit.return_value.all.return_value = [mock_result]

        with patch(
            "app.repositories.channel_snapshot_repository.ChannelSnapshotRepository"
        ) as mock_snap_repo_cls:
            mock_snap_repo = Mock()
            mock_snap_repo.get_growth_7d.return_value = (1000.0, 50)
            mock_snap_repo_cls.return_value = mock_snap_repo

            channels, total = ranking_service.get_channel_ranking(
                user_id=str(uuid4()),
                limit=50,
                offset=0,
                category="Tecnologia",
                sort_by="subscribers",
                order="desc",
            )

        assert len(channels) == 1
        assert total == 10
        assert channels[0]["channel_id"] == "UCtest123"
        assert channels[0]["title"] == "Test Channel"
        assert channels[0]["category"] == "Tecnologia"
        assert "growth_7d" in channels[0]
        assert "growth_30d" in channels[0]

    def test_get_similar_channels(self, ranking_service, mock_db):
        """Testa busca de canais similares."""
        target_channel = Channel(
            id="UCtarget123",
            title="Target Channel",
            sub_count=10000,
            view_count=1000000,
            video_count=100,
        )
        channel_query = Mock()
        channel_query.filter.return_value.first.return_value = target_channel

        uc_query = Mock()
        uc_query.filter.return_value.first.return_value = Mock(category="Tecnologia")

        similar_query = Mock()
        similar_query.join.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = (
            []
        )

        mock_db.query.side_effect = [channel_query, uc_query, similar_query]

        similar = ranking_service.get_similar_channels("UCtarget123", str(uuid4()), limit=5)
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

    def test_generate_grade_explanation(self, ranking_service):
        """Testa geração de explicação da nota (final_score, growth, engagement, consistency, quality)."""
        explanation = ranking_service._generate_grade_explanation(85.0, 80.0, 80.0, 80.0, 80.0)
        assert isinstance(explanation, str)
        assert "A" in explanation or "B" in explanation or "C" in explanation
        assert "Ponto forte" in explanation
        assert "Área a melhorar" in explanation
