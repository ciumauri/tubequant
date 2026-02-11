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
        # Mock do serviço
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            # Mock da estimativa
            mock_estimator.estimate_channel_earnings.return_value = {
                "channel_id": "test_channel",
                "estimated_monthly_views": 100000,
                "cpm": {"min": 15.0, "max": 35.0, "avg": 25.0},
                "earnings_monthly": {"min_usd": 1500.0, "max_usd": 3500.0, "avg_usd": 2500.0},
                "confidence": "alta"
            }
            
            # Mock do ChannelService (importado dentro da função)
            with patch('app.services.channel_service.ChannelService') as mock_channel_service:
                mock_service = Mock()
                mock_channel_service.return_value = mock_service
                
                # Mock de canais do usuário
                mock_service.list_by_user_id.return_value = [
                    (Mock(id="test_channel", title="Test Channel"), Mock())
                ]
                
                response = client.get(
                    "/api/earnings/test_channel/estimate?country_code=US",
                    headers=auth_headers
                )
                
                assert response.status_code == 200
                data = response.json()
                assert data["channel_id"] == "test_channel"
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
        """Testa estimativa de canal não rastreado."""
        with patch('app.services.channel_service.ChannelService') as mock_channel_service:
            mock_service = Mock()
            mock_service.list_by_user_id.return_value = []  # Nenhum canal
            mock_channel_service.return_value = mock_service
            
            response = client.get(
                "/api/earnings/nonexistent/estimate",
                headers=auth_headers
            )
            
            assert response.status_code == 404
            assert "não encontrado" in response.json()["detail"].lower()
    
    def test_get_cpm_benchmarks_success(self, client, auth_headers, mock_db_session):
        """Testa busca de benchmarks com sucesso."""
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            mock_estimator.get_cpm_benchmarks.return_value = {
                "financas": {
                    "countries": [{"country": "US", "cpm_avg": 25.0}],
                    "cpm_global_avg": 15.0,
                    "cpm_min": 5.0,
                    "cpm_max": 35.0,
                    "country_count": 2
                }
            }
            
            response = client.get("/api/earnings/benchmarks", headers=auth_headers)
            
            assert response.status_code == 200
            data = response.json()
            assert "benchmarks" in data
            assert "financas" in data["benchmarks"]
            assert data["benchmarks"]["financas"]["cpm_global_avg"] == 15.0
    
    def test_get_top_earning_channels_success(self, client, auth_headers, mock_db_session):
        """Testa busca de top canais com sucesso."""
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            # Mock do bulk estimate
            mock_estimator.bulk_estimate_channels.return_value = {
                "ch1": {
                    "earnings_monthly": {"min_usd": 1500.0, "max_usd": 3500.0, "avg_usd": 2500.0},
                    "confidence": "alta",
                    "cpm": {"min": 15.0, "max": 35.0, "avg": 25.0}
                },
                "ch2": {
                    "earnings_monthly": {"min_usd": 750.0, "max_usd": 1250.0, "avg_usd": 1000.0},
                    "confidence": "média",
                    "cpm": {"min": 10.0, "max": 20.0, "avg": 15.0}
                }
            }
            
            # Mock do ChannelService
            with patch('app.services.channel_service.ChannelService') as mock_channel_service:
                mock_service = Mock()
                mock_service.list_by_user_id.return_value = [
                    (Mock(id="ch1", title="Channel 1", thumbnail_url="thumb1.jpg", sub_count=100000), "financas"),
                    (Mock(id="ch2", title="Channel 2", thumbnail_url="thumb2.jpg", sub_count=50000), "tecnologia")
                ]
                mock_channel_service.return_value = mock_service
                
                response = client.get("/api/earnings/top-channels?limit=10", headers=auth_headers)
                
                assert response.status_code == 200
                data = response.json()
                assert "channels" in data
                assert len(data["channels"]) == 2
                assert data["channels"][0]["estimated_monthly_earnings_avg"] == 2500.0
                assert data["channels"][1]["estimated_monthly_earnings_avg"] == 1000.0
    
    def test_get_top_earning_channels_no_channels(self, client, auth_headers, mock_db_session):
        """Testa busca de top canais quando não há canais."""
        with patch('app.services.channel_service.ChannelService') as mock_channel_service:
            mock_service = Mock()
            mock_service.list_by_user_id.return_value = []  # Nenhum canal
            mock_channel_service.return_value = mock_service
            
            response = client.get("/api/earnings/top-channels", headers=auth_headers)
            
            assert response.status_code == 200
            data = response.json()
            assert data["channels"] == []
            assert "Nenhum canal rastreado" in data["message"]
    
    def test_bulk_estimate_channels_success(self, client, auth_headers, mock_db_session):
        """Testa estimativa em lote com sucesso."""
        channel_ids = ["ch1", "ch2"]
        
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            mock_estimator.bulk_estimate_channels.return_value = {
                "ch1": {"earnings_monthly": {"avg_usd": 2500.0}},
                "ch2": {"earnings_monthly": {"avg_usd": 1000.0}}
            }
            
            # Mock do ChannelService
            with patch('app.services.channel_service.ChannelService') as mock_channel_service:
                mock_service = Mock()
                mock_service.list_by_user_id.return_value = [
                    (Mock(id="ch1"), "financas"),
                    (Mock(id="ch2"), "tecnologia")
                ]
                mock_channel_service.return_value = mock_service
                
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
        channel_ids = ["invalid1", "invalid2"]
        
        with patch('app.services.channel_service.ChannelService') as mock_channel_service:
            mock_service = Mock()
            mock_service.list_by_user_id.return_value = []  # Nenhum canal válido
            mock_channel_service.return_value = mock_service
            
            response = client.post(
                "/api/earnings/bulk-estimate",
                json=channel_ids,
                headers=auth_headers
            )
            
            assert response.status_code == 400
            data = response.json()
            assert "não encontrados" in data["detail"].lower()
    
    def test_compare_channel_earnings_success(self, client, auth_headers, mock_db_session):
        """Testa comparação de canais com sucesso."""
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            # Mock das estimativas
            mock_estimator.estimate_channel_earnings.side_effect = [
                {
                    "earnings_monthly": {"min_usd": 1500.0, "max_usd": 3500.0, "avg_usd": 2500.0},
                    "earnings_annual": {"avg_usd": 30000.0},
                    "cpm": {"min": 15.0, "max": 35.0, "avg": 25.0},
                    "confidence": "alta"
                },
                {
                    "earnings_monthly": {"min_usd": 750.0, "max_usd": 1250.0, "avg_usd": 1000.0},
                    "earnings_annual": {"avg_usd": 12000.0},
                    "cpm": {"min": 10.0, "max": 20.0, "avg": 15.0},
                    "confidence": "média"
                }
            ]
            
            # Mock do ChannelService
            with patch('app.services.channel_service.ChannelService') as mock_channel_service:
                mock_service = Mock()
                mock_service.get_channel.side_effect = [
                    type('Channel', (), {'id': 'ch1', 'title': 'Channel 1'})(),
                    type('Channel', (), {'id': 'ch2', 'title': 'Channel 2'})()
                ]
                mock_service.list_by_user_id.return_value = [
                    (type('Channel', (), {'id': 'ch1', 'title': 'Channel 1'})(), "financas"),
                    (type('Channel', (), {'id': 'ch2', 'title': 'Channel 2'})(), "tecnologia")
                ]
                mock_channel_service.return_value = mock_service
                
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
        with patch('app.services.channel_service.ChannelService') as mock_channel_service:
            mock_service = Mock()
            mock_service.get_channel.return_value = None  # Canal não encontrado
            mock_service.list_by_user_id.return_value = []  # Nenhum canal do usuário
            mock_channel_service.return_value = mock_service
    
    def test_estimate_channel_earnings_different_periods(self, client, auth_headers, mock_db_session):
        """Testa estimativa com diferentes períodos."""
        with patch('app.api.earnings.AdvancedEarningsEstimator') as mock_estimator_class:
            mock_estimator = Mock()
            mock_estimator_class.return_value = mock_estimator
            
            mock_estimator.estimate_channel_earnings.return_value = {
                "channel_id": "test_channel",
                "period_days": 60,
                "estimated_monthly_views": 200000,
                "earnings_monthly": {"avg_usd": 5000.0}
            }
            
            with patch('app.services.channel_service.ChannelService') as mock_channel_service:
                mock_service = Mock()
                mock_service.list_by_user_id.return_value = [
                    (Mock(id="test_channel"), "financas")
                ]
                mock_channel_service.return_value = mock_service
                
                response = client.get(
                    "/api/earnings/test_channel/estimate?period_days=60&country_code=US",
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
