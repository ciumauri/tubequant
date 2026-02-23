"""
Testes de integração para API de earnings.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, Mock


class TestEarningsAPI:
    """Testes para endpoints de earnings."""
    
    def test_estimate_channel_earnings_success(self, client, auth_headers, mock_db_session):
        """Testa estimativa de ganhos com sucesso."""
        # ID no formato UC... (24 chars) para passar em is_channel_id e evitar get_channel_details
        channel_id = "UCtest123456789012345678"
        with patch('app.api.earnings.EstimateChannelEarningsUseCase') as mock_uc_class, \
             patch('app.api.earnings.ChannelRepository') as MockRepo:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "channel_id": channel_id,
                "estimated_monthly_views": 100000,
                "cpm": {"min": 15.0, "max": 35.0, "avg": 25.0},
                "earnings_monthly": {"min_usd": 1500.0, "max_usd": 3500.0, "avg_usd": 2500.0},
                "confidence": "alta"
            }
            mock_uc_class.return_value = mock_uc
            MockRepo.return_value.get_by_id.return_value = Mock()  # canal já existe no DB

            response = client.get(
                f"/api/earnings/{channel_id}/estimate?country_code=US",
                headers=auth_headers
            )

        assert response.status_code == 200
        data = response.json()
        assert data["channel_id"] == channel_id
        assert "earnings_monthly" in data
        assert "cpm" in data
        assert data["cpm"]["avg"] == 25.0
        assert data["earnings_monthly"]["avg_usd"] == 2500.0
        assert data["confidence"] == "alta"
    
    def test_estimate_channel_earnings_unauthorized(self, client):
        """Testa estimativa sem autorização."""
        response = client.get("/api/earnings/test_channel/estimate")
        
        assert response.status_code == 401
    
    def test_estimate_channel_earnings_channel_not_found(self, client, auth_headers):
        """Testa estimativa quando o use case retorna canal não encontrado."""
        from app.shared.exceptions import ChannelNotFoundError
        channel_id = "UCnonexistent1234567890123"
        with patch('app.api.earnings.EstimateChannelEarningsUseCase') as mock_uc_class, \
             patch('app.api.earnings.ChannelRepository') as MockRepo:
            mock_uc = Mock()
            mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
            mock_uc_class.return_value = mock_uc
            MockRepo.return_value.get_by_id.return_value = Mock()  # canal no DB; use case falha

            response = client.get(
                f"/api/earnings/{channel_id}/estimate",
                headers=auth_headers
            )

        assert response.status_code == 404
        assert "não encontrado" in response.json()["detail"].lower()
    
    def test_get_cpm_benchmarks_success(self, client, auth_headers, mock_db_session):
        """Testa busca de benchmarks com sucesso."""
        with patch('app.api.earnings.GetCpmBenchmarksUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "benchmarks": {
                    "financas": {
                        "countries": [{"country": "US", "cpm_avg": 25.0}],
                        "cpm_global_avg": 15.0,
                        "cpm_min": 5.0,
                        "cpm_max": 35.0,
                        "country_count": 2
                    }
                }
            }
            mock_uc_class.return_value = mock_uc

            response = client.get("/api/earnings/benchmarks", headers=auth_headers)

            assert response.status_code == 200
            data = response.json()
            assert "benchmarks" in data
            assert "financas" in data["benchmarks"]
            assert data["benchmarks"]["financas"]["cpm_global_avg"] == 15.0
    
    def test_get_top_earning_channels_success(self, client, auth_headers, mock_db_session):
        """Testa busca de top canais com sucesso."""
        with patch('app.api.earnings.GetTopEarningChannelsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "channels": [
                    {"channel_id": "ch1", "estimated_monthly_earnings_avg": 2500.0},
                    {"channel_id": "ch2", "estimated_monthly_earnings_avg": 1000.0},
                ],
                "message": ""
            }
            mock_uc_class.return_value = mock_uc

            response = client.get("/api/earnings/top-channels?limit=10", headers=auth_headers)

            assert response.status_code == 200
            data = response.json()
            assert "channels" in data
            assert len(data["channels"]) == 2
            assert data["channels"][0]["estimated_monthly_earnings_avg"] == 2500.0
            assert data["channels"][1]["estimated_monthly_earnings_avg"] == 1000.0
    
    def test_get_top_earning_channels_no_channels(self, client, auth_headers, mock_db_session):
        """Testa busca de top canais quando não há canais."""
        with patch('app.api.earnings.GetTopEarningChannelsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.return_value = {"channels": [], "message": "Nenhum canal rastreado"}
            mock_uc_class.return_value = mock_uc

            response = client.get("/api/earnings/top-channels", headers=auth_headers)

            assert response.status_code == 200
            data = response.json()
            assert data["channels"] == []
            assert "Nenhum canal rastreado" in data["message"]
    
    def test_bulk_estimate_channels_success(self, client, auth_headers, mock_db_session):
        """Testa estimativa em lote com sucesso."""
        channel_ids = ["ch1", "ch2"]

        with patch('app.api.earnings.BulkEstimateChannelsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "results": {"ch1": {"earnings_monthly": {"avg_usd": 2500.0}}, "ch2": {"earnings_monthly": {"avg_usd": 1000.0}}},
                "processed_channels": 2
            }
            mock_uc_class.return_value = mock_uc

            response = client.post(
                "/api/earnings/bulk-estimate?country_code=US",
                json=channel_ids,
                headers=auth_headers
            )

            assert response.status_code == 200
            data = response.json()
            assert "results" in data
            assert "ch1" in data["results"]
            assert "ch2" in data["results"]
            assert data["processed_channels"] == 2
    
    def test_bulk_estimate_channels_invalid_channels(self, client, auth_headers, mock_db_session):
        """Testa estimativa em lote com canais inválidos."""
        from app.shared.exceptions import ChannelNotFoundError
        channel_ids = ["invalid1", "invalid2"]

        with patch('app.api.earnings.BulkEstimateChannelsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.side_effect = ChannelNotFoundError("Canais não encontrados")
            mock_uc_class.return_value = mock_uc

            response = client.post(
                "/api/earnings/bulk-estimate",
                json=channel_ids,
                headers=auth_headers
            )

            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
    
    def test_compare_channel_earnings_success(self, client, auth_headers, mock_db_session):
        """Testa comparação de canais com sucesso."""
        with patch('app.api.earnings.CompareChannelEarningsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "channel1": {"earnings_monthly": {"avg_usd": 2500.0}},
                "channel2": {"earnings_monthly": {"avg_usd": 1000.0}},
                "winner": "ch1",
                "difference": 1500.0
            }
            mock_uc_class.return_value = mock_uc

            response = client.get(
                "/api/earnings/comparison/ch1/ch2",
                headers=auth_headers
            )

            assert response.status_code == 200
            data = response.json()
            assert "channel1" in data
            assert "channel2" in data
            assert "winner" in data
            assert "difference" in data
    
    def test_compare_channel_earnings_channel_not_found(self, client, auth_headers, mock_db_session):
        """Testa comparação com canal não encontrado."""
        from app.shared.exceptions import ChannelNotFoundError
        with patch('app.api.earnings.CompareChannelEarningsUseCase') as mock_uc_class:
            mock_uc = Mock()
            mock_uc.execute.side_effect = ChannelNotFoundError("Canal não encontrado")
            mock_uc_class.return_value = mock_uc

            response = client.get("/api/earnings/comparison/ch1/ch2", headers=auth_headers)
            assert response.status_code == 404
    
    def test_estimate_channel_earnings_different_periods(self, client, auth_headers, mock_db_session):
        """Testa estimativa com diferentes períodos."""
        channel_id = "UCtest123456789012345678"
        with patch('app.api.earnings.EstimateChannelEarningsUseCase') as mock_uc_class, \
             patch('app.api.earnings.ChannelRepository') as MockRepo:
            mock_uc = Mock()
            mock_uc.execute.return_value = {
                "channel_id": channel_id,
                "period_days": 60,
                "estimated_monthly_views": 200000,
                "earnings_monthly": {"avg_usd": 5000.0}
            }
            mock_uc_class.return_value = mock_uc
            MockRepo.return_value.get_by_id.return_value = Mock()

            response = client.get(
                f"/api/earnings/{channel_id}/estimate?period_days=60&country_code=US",
                headers=auth_headers
            )

        assert response.status_code == 200
        data = response.json()
        assert data["period_days"] == 60
        assert data["estimated_monthly_views"] == 200000
    
    def test_estimate_channel_earnings_invalid_period(self, client, auth_headers, mock_db_session):
        """Testa estimativa com período inválido."""
        response = client.get(
            "/api/earnings/test_channel/estimate?period_days=400",  # Acima do limite (365)
            headers=auth_headers
        )
        
        # FastAPI deve validar o parâmetro automaticamente
        assert response.status_code == 422  # Validation error
