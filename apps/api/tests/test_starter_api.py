"""Testes de integração para endpoints da API Starter."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
import json

from app.main import app
from app.models.user import User
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore


@pytest.fixture
def client():
    """Cliente de teste FastAPI."""
    return TestClient(app)


@pytest.fixture
def mock_user():
    """Usuário mock para autenticação."""
    return User(
        id="user123",
        email="test@example.com",
        name="Test User"
    )


@pytest.fixture
def mock_niche():
    """Nicho mock para testes."""
    return Niche(
        id=1,
        name="Tecnologia",
        category="Tech",
        description="Conteúdo sobre tecnologia",
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def mock_subniche():
    """Subnicho mock para testes."""
    return Subniche(
        id=1,
        niche_id=1,
        name="Programação",
        description="Conteúdo sobre programação",
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def mock_niche_score():
    """Score de niche mock para testes."""
    return NicheScore(
        id=1,
        niche_id=1,
        score=85.5,
        competition_score=30.0,
        growth_score=90.0,
        monetization_score=80.0,
        outlier_rate=25.0,
        avg_vph=1500.0,
        calculated_at=datetime.now(timezone.utc)
    )


class TestNichesEndpoints:
    """Testes para endpoints de nichos."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niches_success(self, mock_service_class, mock_auth, client, mock_niche_score, mock_niche):
        """Testa obtenção de nichos com sucesso."""
        # Mock autenticação
        mock_auth.return_value = Mock()
        
        # Mock serviço
        mock_service = Mock()
        mock_service.niche_score_repo.get_all_latest.return_value = [mock_niche_score]
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches")
        
        assert response.status_code == 200
        data = response.json()
        assert "niches" in data
        assert "total" in data
        assert len(data["niches"]) == 1
        assert data["niches"][0]["id"] == 1
        assert data["niches"][0]["name"] == "Tecnologia"
        assert data["niches"][0]["score"] == 85.5
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niches_with_sorting(self, mock_service_class, mock_auth, client, mock_niche_score, mock_niche):
        """Testa ordenação de nichos."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.niche_score_repo.get_all_latest.return_value = [mock_niche_score]
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches?sort_by=growth&order=desc")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["niches"]) == 1
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niche_by_id_success(self, mock_service_class, mock_auth, client, mock_niche, mock_niche_score):
        """Testa obtenção de niche por ID."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service.niche_score_repo.get_latest_by_niche_id.return_value = mock_niche_score
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == 1
        assert data["name"] == "Tecnologia"
        assert data["score"] == 85.5
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niche_not_found(self, mock_service_class, mock_auth, client):
        """Testa niche não encontrado."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/999")
        
        assert response.status_code == 404
        assert "Niche not found" in response.json()["detail"]


class TestSubnichesEndpoints:
    """Testes para endpoints de subnichos."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niche_subniches_success(self, mock_service_class, mock_auth, client, mock_niche, mock_subniche):
        """Testa obtenção de subnichos de um niche."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service.get_niche_subniches.return_value = [mock_subniche]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/1/subniches")
        
        assert response.status_code == 200
        data = response.json()
        assert "subniches" in data
        assert "total" in data
        assert len(data["subniches"]) == 1
        assert data["subniches"][0]["id"] == 1
        assert data["subniches"][0]["name"] == "Programação"
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_subniche_formats_success(self, mock_service_class, mock_auth, client, mock_subniche):
        """Testa obtenção de formatos de subnicho."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.subniche_repo.get_by_id.return_value = mock_subniche
        mock_service.get_subniche_formats.return_value = [
            {
                "id": 1,
                "name": "Tutorial Rápido",
                "recommended_duration_seconds": 300
            }
        ]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/subniches/1/formats")
        
        assert response.status_code == 200
        data = response.json()
        assert "formats" in data
        assert "total" in data
        assert len(data["formats"]) == 1
        assert data["formats"][0]["name"] == "Tutorial Rápido"


class TestRecommendationsEndpoints:
    """Testes para endpoints de recomendações."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_recommendations_success(self, mock_service_class, mock_auth, client, mock_niche, mock_subniche):
        """Testa obtenção de recomendações com sucesso."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.get_recommendations.return_value = ([mock_niche], [mock_subniche])
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/recommendations?goal=income&country=BR")
        
        assert response.status_code == 200
        data = response.json()
        assert "niches" in data
        assert "subniches" in data
        assert "total_results" in data
        assert "filters_applied" in data
        assert len(data["niches"]) == 1
        assert len(data["subniches"]) == 1
        assert data["filters_applied"]["goal"] == "income"
        assert data["filters_applied"]["country"] == "BR"
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_recommendations_with_time_filter(self, mock_service_class, mock_auth, client):
        """Testa recomendações com filtro de tempo."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.get_recommendations.return_value = ([], [])
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/recommendations?goal=personal&time_available_hours=10")
        
        assert response.status_code == 200
        data = response.json()
        assert data["filters_applied"]["time_available_hours"] == 10


class TestContentPlanEndpoints:
    """Testes para endpoints de planos de conteúdo."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_generate_content_plan_success(self, mock_service_class, mock_auth, client):
        """Testa geração de plano de conteúdo com sucesso."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.generate_content_plan.return_value = {
            "plan_id": "plan123",
            "period_days": 7,
            "daily_tasks": [
                {"day": 1, "title": "Primeiro vídeo", "script": "Script do dia 1"}
            ]
        }
        mock_service_class.return_value = mock_service
        
        plan_data = {
            "niche_id": 1,
            "subniche_id": 1,
            "period_days": 7,
            "goal": "income"
        }
        
        response = client.post("/api/starter/content-plan", json=plan_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "plan_id" in data
        assert data["period_days"] == 7
        assert "daily_tasks" in data
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_content_plan_status(self, mock_service_class, mock_auth, client):
        """Testa obtenção de status de plano de conteúdo."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.get_content_plan_status.return_value = {
            "has_active_plan": True,
            "plan_id": "plan123",
            "completion_rate": 0.3
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/content-plan/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["has_active_plan"] is True
        assert data["plan_id"] == "plan123"
        assert data["completion_rate"] == 0.3
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_update_plan_progress_success(self, mock_service_class, mock_auth, client):
        """Testa atualização de progresso do plano."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.content_plan_repo.get_by_id.return_value = Mock(user_id="user123")
        mock_service.update_progress.return_value = 0.5
        mock_service.get_plan_progress.return_value = ([Mock(step="day1", status="completed")], 0.5)
        mock_service_class.return_value = mock_service
        
        progress_data = {
            "step": "day1",
            "status": "completed"
        }
        
        response = client.patch("/api/starter/content-plan/plan123/progress", json=progress_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "progress" in data
        assert "completion_rate" in data
        assert "next_step" in data


class TestClassificationEndpoints:
    """Testes para endpoints de classificação."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_classify_video_success(self, mock_service_class, mock_auth, client):
        """Testa classificação de vídeo com sucesso."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.classify_video.return_value = (1, 2)
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/classify/video123")
        
        assert response.status_code == 200
        data = response.json()
        assert data["video_id"] == "video123"
        assert data["niche_id"] == 1
        assert data["subniche_id"] == 2
        assert "classified_at" in data
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_batch_classify_videos_success(self, mock_service_class, mock_auth, client):
        """Testa classificação em lote com sucesso."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.batch_classify_videos.return_value = {
            "v1": (1, 1),
            "v2": (1, 2),
            "v3": (2, 3)
        }
        mock_service_class.return_value = mock_service
        
        batch_data = {
            "video_ids": ["v1", "v2", "v3"]
        }
        
        response = client.post("/api/starter/classify/batch", json=batch_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total_videos" in data
        assert "classified_count" in data
        assert data["total_videos"] == 3
        assert data["classified_count"] == 3
        assert len(data["results"]) == 3
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_batch_classify_too_many_videos(self, mock_service_class, mock_auth, client):
        """Testa limite de vídeos na classificação em lote."""
        mock_auth.return_value = Mock()
        
        # Criar lista com mais de 100 vídeos
        video_ids = [f"v{i}" for i in range(101)]
        batch_data = {"video_ids": video_ids}
        
        response = client.post("/api/starter/classify/batch", json=batch_data)
        
        assert response.status_code == 400
        assert "Maximum 100 videos per batch" in response.json()["detail"]
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_classifier_stats(self, mock_service_class, mock_auth, client):
        """Testa obtenção de estatísticas do classificador."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.get_classifier_stats.return_value = {
            "total_niches": 10,
            "total_subniches": 25,
            "niche_keywords_count": 50,
            "subniche_keywords_count": 100
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/classifier/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert "stats" in data
        assert "retrieved_at" in data
        assert data["stats"]["total_niches"] == 10
        assert data["stats"]["total_subniches"] == 25


class TestCacheEndpoints:
    """Testes para endpoints de cache."""
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_cache_stats(self, mock_service_class, mock_auth, client):
        """Testa obtenção de estatísticas do cache."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.cache.get_cache_stats.return_value = {
            "type": "memory",
            "total_keys": 10,
            "active_keys": 8,
            "expired_keys": 2
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/cache/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert "cache_stats" in data
        assert "retrieved_at" in data
        assert data["cache_stats"]["type"] == "memory"
        assert data["cache_stats"]["total_keys"] == 10
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_clear_cache_all(self, mock_service_class, mock_auth, client):
        """Testa limpeza de todo cache."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.cache.invalidate_recommendations_cache.return_value = 5
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/cache/clear")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "cleared_keys" in data
        assert "cleared_at" in data
        assert data["cleared_keys"] == 5
        assert "All recommendation cache cleared" in data["message"]
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_clear_cache_pattern(self, mock_service_class, mock_auth, client):
        """Testa limpeza de cache com padrão."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.cache.cache.clear_pattern.return_value = 3
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/cache/clear?pattern=niche")
        
        assert response.status_code == 200
        data = response.json()
        assert data["cleared_keys"] == 3
        assert "niche" in data["message"]


class TestErrorHandling:
    """Testes para tratamento de erros."""
    
    @patch('app.api.starter.get_current_user')
    def test_unauthorized_access(self, mock_auth, client):
        """Testa acesso não autorizado."""
        mock_auth.side_effect = Exception("Not authenticated")
        
        response = client.get("/api/starter/niches")
        
        # Deve retornar erro de autenticação
        assert response.status_code in [401, 403]
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_service_error_handling(self, mock_service_class, mock_auth, client):
        """Testa tratamento de erros do serviço."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.generate_content_plan.side_effect = ValueError("Invalid niche")
        mock_service_class.return_value = mock_service
        
        plan_data = {
            "niche_id": 999,
            "period_days": 7
        }
        
        response = client.post("/api/starter/content-plan", json=plan_data)
        
        assert response.status_code == 400
        assert "Invalid niche" in response.json()["detail"]
    
    @patch('app.api.starter.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_internal_server_error(self, mock_service_class, mock_auth, client):
        """Testa tratamento de erro interno do servidor."""
        mock_auth.return_value = Mock()
        
        mock_service = Mock()
        mock_service.classify_video.side_effect = Exception("Database error")
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/classify/video123")
        
        assert response.status_code == 500


if __name__ == "__main__":
    pytest.main([__file__])
