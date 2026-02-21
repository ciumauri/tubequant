"""Testes de integração para endpoints da API Starter."""
import json
import uuid
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore


@pytest.fixture
def client():
    """Cliente de teste FastAPI."""
    # Override da dependência de autenticação para testes
    from app.models.user import UserRole
    from unittest.mock import Mock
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


@pytest.fixture
def mock_user():
    """Usuário mock para autenticação."""
    from app.models.user import UserRole
    import uuid
    return User(
        id=uuid.uuid4(),
        email="test@example.com",
        role=UserRole.USER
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

    @patch('app.api.starter.GetNicheRankingUseCase')
    def test_get_niches_success(self, mock_uc_class, client, mock_niche_score, mock_niche):
        """Testa obtenção de nichos com sucesso."""
        from app.schemas.starter import NicheWithScore, NichesResponse
        mock_uc = Mock()
        nws = NicheWithScore(
            id=mock_niche.id, name=mock_niche.name, category=mock_niche.category,
            description=mock_niche.description, created_at=mock_niche.created_at,
            score=mock_niche_score.score, competition_score=mock_niche_score.competition_score,
            growth_score=mock_niche_score.growth_score, monetization_score=mock_niche_score.monetization_score,
            outlier_rate=mock_niche_score.outlier_rate, avg_vph=mock_niche_score.avg_vph,
            score_calculated_at=mock_niche_score.calculated_at,
        )
        mock_uc.execute.return_value = NichesResponse(niches=[nws], total=1)
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/niches")
        assert response.status_code == 200
        data = response.json()
        assert "niches" in data
        assert "total" in data
        assert len(data["niches"]) == 1
        assert data["niches"][0]["id"] == 1
        assert data["niches"][0]["name"] == "Tecnologia"
        assert data["niches"][0]["score"] == 85.5
    
    @patch('app.api.starter.GetNicheRankingUseCase')
    def test_get_niches_with_sorting(self, mock_uc_class, client, mock_niche_score, mock_niche):
        """Testa ordenação de nichos."""
        from app.schemas.starter import NicheWithScore, NichesResponse
        mock_uc = Mock()
        nws = NicheWithScore(
            id=mock_niche.id, name=mock_niche.name, category=mock_niche.category,
            description=mock_niche.description, created_at=mock_niche.created_at,
            score=mock_niche_score.score, competition_score=mock_niche_score.competition_score,
            growth_score=mock_niche_score.growth_score, monetization_score=mock_niche_score.monetization_score,
            outlier_rate=mock_niche_score.outlier_rate, avg_vph=mock_niche_score.avg_vph,
            score_calculated_at=mock_niche_score.calculated_at,
        )
        mock_uc.execute.return_value = NichesResponse(niches=[nws], total=1)
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/niches?sort_by=growth&order=desc")
        assert response.status_code == 200
        data = response.json()
        assert len(data["niches"]) == 1
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetNicheByIdUseCase')
    def test_get_niche_by_id_success(self, mock_uc_class, mock_auth, client, mock_niche, mock_niche_score):
        """Testa obtenção de niche por ID."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "id": 1,
            "name": "Tecnologia",
            "category": "Tech",
            "description": "Conteúdo sobre tecnologia",
            "created_at": mock_niche.created_at.isoformat(),
            "score": 85.5,
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/1")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == 1
        assert data["name"] == "Tecnologia"
        assert data["score"] == 85.5

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetNicheByIdUseCase')
    def test_get_niche_not_found(self, mock_uc_class, mock_auth, client):
        """Testa niche não encontrado."""
        from app.shared.exceptions import NicheNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = NicheNotFoundError("Niche not found")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/999")

        assert response.status_code == 404
        assert "detail" in response.json()
    
    @patch('app.api.starter.GetNicheRankingUseCase')
    def test_get_niches_sort_by_growth(self, mock_uc_class, client, mock_niche_score, mock_niche):
        from app.schemas.starter import NicheWithScore, NichesResponse
        mock_uc = Mock()
        nws = NicheWithScore(id=1, name="T", category="C", description="D", created_at=mock_niche.created_at, score=85.0, competition_score=30.0, growth_score=90.0, monetization_score=80.0, outlier_rate=25.0, avg_vph=1500.0, score_calculated_at=mock_niche_score.calculated_at)
        mock_uc.execute.return_value = NichesResponse(niches=[nws], total=1)
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/niches?sort_by=growth&order=desc")
        assert response.status_code == 200
        assert "niches" in response.json()

    @patch('app.api.starter.GetNicheRankingUseCase')
    def test_get_niches_sort_by_monetization(self, mock_uc_class, client, mock_niche_score, mock_niche):
        from app.schemas.starter import NicheWithScore, NichesResponse
        mock_uc = Mock()
        nws = NicheWithScore(id=1, name="T", category="C", description="D", created_at=mock_niche.created_at, score=85.0, competition_score=30.0, growth_score=90.0, monetization_score=80.0, outlier_rate=25.0, avg_vph=1500.0, score_calculated_at=mock_niche_score.calculated_at)
        mock_uc.execute.return_value = NichesResponse(niches=[nws], total=1)
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/niches?sort_by=monetization&order=asc")
        assert response.status_code == 200
        assert "niches" in response.json()

    @patch('app.api.starter.GetNicheRankingUseCase')
    def test_get_niches_sort_by_competition(self, mock_uc_class, client, mock_niche_score, mock_niche):
        from app.schemas.starter import NicheWithScore, NichesResponse
        mock_uc = Mock()
        nws = NicheWithScore(id=1, name="T", category="C", description="D", created_at=mock_niche.created_at, score=85.0, competition_score=30.0, growth_score=90.0, monetization_score=80.0, outlier_rate=25.0, avg_vph=1500.0, score_calculated_at=mock_niche_score.calculated_at)
        mock_uc.execute.return_value = NichesResponse(niches=[nws], total=1)
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/niches?sort_by=competition&order=desc")
        assert response.status_code == 200
        assert "niches" in response.json()


class TestSubnichesEndpoints:
    """Testes para endpoints de subnichos."""
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetNicheSubnichesUseCase')
    def test_get_niche_subniches_success(self, mock_uc_class, mock_auth, client, mock_niche, mock_subniche):
        """Testa obtenção de subnichos de um niche."""
        mock_uc = Mock()
        mock_uc.execute.return_value = [mock_subniche]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/1/subniches")

        assert response.status_code == 200
        data = response.json()
        assert "subniches" in data
        assert "total" in data
        assert len(data["subniches"]) == 1
        assert data["subniches"][0]["id"] == 1
        assert data["subniches"][0]["name"] == "Programação"

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetNicheSubnichesUseCase')
    def test_get_niche_subniches_not_found(self, mock_uc_class, mock_auth, client):
        """Testa obtenção de subnichos de nicho inexistente."""
        from app.shared.exceptions import NicheNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = NicheNotFoundError("Niche not found")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/999/subniches")

        assert response.status_code == 404
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetSubnicheFormatsUseCase')
    def test_get_subniche_formats_success(self, mock_uc_class, mock_auth, client):
        """Testa obtenção de formatos de subnicho."""
        from datetime import datetime, timezone
        mock_uc = Mock()
        mock_uc.execute.return_value = [
            {"id": 1, "name": "Tutorial Rápido", "recommended_duration_seconds": 300, "subniche_id": 1, "niche_id": 1, "created_at": datetime.now(timezone.utc)}
        ]
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/subniches/1/formats")
        assert response.status_code == 200
        data = response.json()
        assert "formats" in data
        assert "total" in data
        assert len(data["formats"]) == 1
        assert data["formats"][0]["name"] == "Tutorial Rápido"


class TestRecommendationsEndpoints:
    """Testes para endpoints de recomendações."""
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetRecommendationsUseCase')
    def test_get_recommendations_success(self, mock_uc_class, mock_auth, client, mock_niche, mock_subniche):
        """Testa obtenção de recomendações com sucesso."""
        from app.schemas.starter import NicheWithScore, SubnicheWithScore
        mock_uc = Mock()
        nws = NicheWithScore(id=mock_niche.id, name=mock_niche.name, category=mock_niche.category, description=mock_niche.description, created_at=mock_niche.created_at, score=None, competition_score=None, growth_score=None, monetization_score=None, outlier_rate=None, avg_vph=None, score_calculated_at=None)
        sws = SubnicheWithScore(id=mock_subniche.id, name=mock_subniche.name, description=mock_subniche.description, niche_id=mock_subniche.niche_id, created_at=mock_subniche.created_at, score=None, competition_score=None, growth_score=None, monetization_score=None, outlier_rate=None, avg_vph=None, score_calculated_at=None)
        mock_uc.execute.return_value = ([nws], [sws])
        mock_uc_class.return_value = mock_uc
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetRecommendationsUseCase')
    def test_get_recommendations_with_time_filter(self, mock_uc_class, mock_auth, client):
        """Testa recomendações com filtro de tempo."""
        mock_uc = Mock()
        mock_uc.execute.return_value = ([], [])
        mock_uc_class.return_value = mock_uc
        response = client.get("/api/starter/recommendations?goal=personal&time_available_hours=10")
        
        assert response.status_code == 200
        data = response.json()
        assert data["filters_applied"]["time_available_hours"] == 10


class TestContentPlanEndpoints:
    """Testes para endpoints de planos de conteúdo."""
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GenerateContentPlanUseCase')
    def test_generate_content_plan_success(self, mock_uc_class, mock_auth, client):
        """Testa geração de plano de conteúdo com sucesso."""
        mock_auth.return_value = Mock()
        from datetime import datetime, timezone
        import uuid
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "plan": {
                "id": str(uuid.uuid4()),
                "user_id": str(uuid.uuid4()),
                "niche_id": 1,
                "subniche_id": 1,
                "period_days": 7,
                "plan_json": json.dumps({
                    "daily_tasks": [
                        {"day": 1, "title": "Primeiro vídeo", "script": "Script do dia 1"}
                    ]
                }),
                "created_at": datetime.now(timezone.utc)
            },
            "estimated_videos": 7,
            "difficulty_level": "medium",
            "success_probability": 0.75
        }
        mock_uc_class.return_value = mock_uc
        plan_data = {
            "niche_id": "1",  # Schema espera string
            "subniche_id": 1,
            "period_days": 7,
            "goal": "income"
        }
        
        response = client.post("/api/starter/content-plan", json=plan_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "plan" in data
        assert "estimated_videos" in data
        assert "difficulty_level" in data
        assert "success_probability" in data
        assert data["plan"]["period_days"] == 7

    @patch('app.api.dependencies.get_current_user')
    def test_generate_content_plan_rejects_invalid_period_days(self, mock_auth, client):
        """period_days deve ser 7, 14 ou 30; outros valores retornam 422."""
        mock_auth.return_value = Mock(id=uuid.uuid4(), email="u@u.com", role="pro")
        response = client.post(
            "/api/starter/content-plan",
            json={"niche_id": "Tech", "period_days": 5},
        )
        assert response.status_code == 422
        response = client.post(
            "/api/starter/content-plan",
            json={"niche_id": "Tech", "period_days": 90},
        )
        assert response.status_code == 422

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GenerateContentPlanUseCase')
    def test_generate_content_plan_accepts_7_14_30(self, mock_uc_class, mock_auth, client):
        """period_days 7, 14 e 30 são aceitos."""
        mock_auth.return_value = Mock(id=uuid.uuid4(), email="u@u.com", role="pro")
        mock_uc = Mock()
        mock_uc_class.return_value = mock_uc
        for days in (7, 14, 30):
            mock_uc.execute.return_value = {
                "plan": {"id": "p1", "user_id": "u1", "niche_id": 1, "subniche_id": None, "period_days": days, "plan_json": "{}", "created_at": "2024-01-15T12:00:00Z"},
                "estimated_videos": 5,
                "difficulty_level": "easy",
                "success_probability": 0.8,
            }
            r = client.post("/api/starter/content-plan", json={"niche_id": "Tech", "period_days": days})
            assert r.status_code == 200, f"period_days={days}"
            assert r.json()["plan"]["period_days"] == days

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetContentPlanStatusUseCase')
    def test_get_content_plan_status(self, mock_uc_class, mock_auth, client):
        """Testa obtenção de status de plano de conteúdo."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "has_session": True,
            "has_plan": True,
            "session_id": "session123",
            "selected_niche": "1",
            "selected_subniche": "1",
            "last_plan_id": "plan123"
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/content-plan/status")

        assert response.status_code == 200
        data = response.json()
        assert data["has_plan"] is True
        assert data["has_session"] is True
        assert data["last_plan_id"] == "plan123"
    
    @patch('app.api.starter.GetPlanProgressUseCase')
    @patch('app.api.starter.UpdateUserProgressUseCase')
    @patch('app.api.starter.GetContentPlanByIdUseCase')
    def test_update_plan_progress_success(self, mock_plan_uc_class, mock_update_uc_class, mock_progress_uc_class, client):
        """Testa atualização de progresso do plano."""
        mock_plan_uc = Mock()
        mock_plan_uc.execute.return_value = Mock(user_id=Mock())
        mock_plan_uc_class.return_value = mock_plan_uc

        mock_update_uc = Mock()
        mock_update_uc.execute.return_value = 0.5
        mock_update_uc_class.return_value = mock_update_uc

        from datetime import datetime
        mock_progress = Mock()
        mock_progress.id = 1
        mock_progress.step = "day1"
        mock_progress.status = "completed"
        mock_progress.plan_id = "plan123"
        mock_progress.user_id = "user-id"
        mock_progress.updated_at = datetime.utcnow()
        mock_progress_uc = Mock()
        mock_progress_uc.execute.return_value = ([mock_progress], 0.5)
        mock_progress_uc_class.return_value = mock_progress_uc

        progress_data = {"step": "day1", "status": "completed"}
        response = client.patch("/api/starter/content-plan/plan123/progress", json=progress_data)

        assert response.status_code == 200
        data = response.json()
        assert "progress" in data
        assert "completion_rate" in data
        assert "next_step" in data


class TestClassificationEndpoints:
    """Testes para endpoints de classificação."""
    
    @patch('app.api.starter.ClassifyVideoUseCase')
    def test_classify_video_success(self, mock_uc_class, client):
        """Testa classificação de vídeo com sucesso."""
        mock_uc = Mock()
        mock_uc.execute.return_value = (1, 2)
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/classify/video123")

        assert response.status_code == 200
        data = response.json()
        assert data["video_id"] == "video123"
        assert data["niche_id"] == 1
        assert data["subniche_id"] == 2
        assert "classified_at" in data

    @patch('app.api.starter.BatchClassifyVideosUseCase')
    def test_batch_classify_videos_success(self, mock_uc_class, client):
        """Testa classificação em lote com sucesso."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"v1": (1, 1), "v2": (1, 2), "v3": (2, 3)}
        mock_uc_class.return_value = mock_uc

        batch_data = {"video_ids": ["v1", "v2", "v3"]}
        response = client.post("/api/starter/classify/batch", json=batch_data)

        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total_videos" in data
        assert "classified_count" in data
        assert data["total_videos"] == 3
        assert data["classified_count"] == 3
        assert len(data["results"]) == 3

    @patch('app.api.dependencies.get_current_user')
    def test_batch_classify_too_many_videos(self, mock_auth, client):
        """Testa limite de vídeos na classificação em lote."""
        mock_auth.return_value = Mock()
        video_ids = [f"v{i}" for i in range(101)]
        batch_data = {"video_ids": video_ids}
        response = client.post("/api/starter/classify/batch", json=batch_data)
        assert response.status_code == 400
        assert "Maximum 100 videos per batch" in response.json()["detail"]

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetClassifierStatsUseCase')
    def test_get_classifier_stats(self, mock_uc_class, mock_auth, client):
        """Testa obtenção de estatísticas do classificador."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "total_niches": 10,
            "total_subniches": 25,
            "niche_keywords_count": 50,
            "subniche_keywords_count": 100
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/classifier/stats")

        assert response.status_code == 200
        data = response.json()
        assert "stats" in data
        assert "retrieved_at" in data
        assert data["stats"]["total_niches"] == 10
        assert data["stats"]["total_subniches"] == 25


class TestCacheEndpoints:
    """Testes para endpoints de cache."""

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.GetCacheStatsUseCase')
    def test_get_cache_stats(self, mock_uc_class, mock_auth, client):
        """Testa obtenção de estatísticas do cache."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "type": "memory",
            "total_keys": 10,
            "active_keys": 8,
            "expired_keys": 2
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/cache/stats")

        assert response.status_code == 200
        data = response.json()
        assert "cache_stats" in data
        assert "retrieved_at" in data
        assert data["cache_stats"]["type"] == "memory"
        assert data["cache_stats"]["total_keys"] == 10

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.ClearRecommendationCacheUseCase')
    def test_clear_cache_all(self, mock_uc_class, mock_auth, client):
        """Testa limpeza de todo cache."""
        mock_uc = Mock()
        mock_uc.execute.return_value = (5, "All recommendation cache cleared")
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/cache/clear")

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "cleared_keys" in data
        assert "cleared_at" in data
        assert data["cleared_keys"] == 5
        assert "All recommendation cache cleared" in data["message"]

    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.ClearRecommendationCacheUseCase')
    def test_clear_cache_pattern(self, mock_uc_class, mock_auth, client):
        """Testa limpeza de cache com padrão."""
        mock_uc = Mock()
        mock_uc.execute.return_value = (3, "Cache cleared for pattern niche")
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/cache/clear?pattern=niche")
        
        assert response.status_code == 200
        data = response.json()
        assert data["cleared_keys"] == 3
        assert data["cleared_keys"] == 3


class TestErrorHandling:
    """Testes para tratamento de erros."""
    
    def test_unauthorized_access(self, client):
        """Testa acesso não autorizado."""
        # Teste de acesso não autorizado - remover override de autenticação
        app.dependency_overrides.pop(get_current_user, None)
        
        response = client.get("/api/starter/niches")
        
        # Deve retornar erro de autenticação
        assert response.status_code in [401, 403]
    
    @patch('app.api.starter.GenerateContentPlanUseCase')
    def test_service_error_handling(self, mock_uc_class, client):
        """Testa tratamento de erros do serviço."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = ValueError("Invalid niche")
        mock_uc_class.return_value = mock_uc
        plan_data = {"niche_id": "999", "period_days": 7}
        response = client.post("/api/starter/content-plan", json=plan_data)
        assert response.status_code in [400, 422, 500]
        if response.status_code == 400:
            assert "Invalid niche" in response.json()["detail"]

    @patch('app.api.starter.ClassifyVideoUseCase')
    def test_internal_server_error(self, mock_uc_class, client):
        """Testa tratamento de erro interno do servidor."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = Exception("Database error")
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/classify/video123")

        assert response.status_code == 500
        assert "Database error" in response.json()["detail"] or "Erro ao classificar" in response.json()["detail"]


class TestAdditionalEndpoints:
    """Testes para endpoints adicionais não cobertos."""
    
    @patch('app.api.starter.GetNicheScoreUseCase')
    def test_get_niche_score_success(self, mock_uc_class, client, mock_niche, mock_niche_score):
        """Testa obtenção de score de nicho."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "niche_id": 1,
            "score": float(mock_niche_score.score),
            "competition_score": 30.0,
            "growth_score": 90.0,
            "monetization_score": 80.0,
            "outlier_rate": 25.0,
            "avg_vph": 1500.0,
            "calculated_at": mock_niche_score.calculated_at.isoformat(),
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/1/score")

        assert response.status_code == 200
        data = response.json()
        assert "score" in data
        assert data["niche_id"] == 1

    @patch('app.api.starter.GetNicheScoreUseCase')
    def test_get_niche_score_not_found(self, mock_uc_class, client):
        """Testa obtenção de score de nicho inexistente."""
        from app.shared.exceptions import NicheNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = NicheNotFoundError("Niche not found")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/999/score")

        assert response.status_code == 404

    @patch('app.api.starter.GetNicheScoreUseCase')
    def test_get_niche_score_no_score(self, mock_uc_class, client, mock_niche):
        """Testa obtenção de score quando não há score calculado."""
        from app.shared.exceptions import ResourceNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ResourceNotFoundError("No score")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/niches/1/score")

        assert response.status_code == 404
    
    @patch('app.api.starter.GetSubnicheTopOutliersUseCase')
    def test_get_subniche_top_outliers_success(self, mock_uc_class, client, mock_subniche):
        """Testa obtenção de outliers de subnicho."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"outliers": [], "total": 0}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/subniches/1/top-outliers?limit=10&days=30")

        assert response.status_code == 200
        data = response.json()
        assert "outliers" in data
        assert "total" in data

    @patch('app.api.starter.GetSubnicheTopOutliersUseCase')
    def test_get_subniche_top_outliers_not_found(self, mock_uc_class, client):
        """Testa obtenção de outliers de subnicho inexistente."""
        from app.shared.exceptions import ResourceNotFoundError
        mock_uc = Mock()
        mock_uc.execute.side_effect = ResourceNotFoundError("Subniche not found")
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/subniches/999/top-outliers")

        assert response.status_code == 404
    
    @patch('app.api.starter.GetPlanProgressUseCase')
    @patch('app.api.starter.GetContentPlanByIdUseCase')
    def test_get_content_plan_success(self, mock_plan_uc_class, mock_progress_uc_class, client):
        """Testa obtenção de plano de conteúdo."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        mock_plan_uc = Mock()
        mock_plan_uc.execute.return_value = {"id": mock_plan_id, "user_id": str(uuid.uuid4()), "niche_id": 1, "period_days": 7}
        mock_plan_uc_class.return_value = mock_plan_uc
        mock_progress_uc = Mock()
        mock_progress_uc.execute.return_value = ([], 0.0)
        mock_progress_uc_class.return_value = mock_progress_uc

        response = client.get(f"/api/starter/content-plan/{mock_plan_id}")

        assert response.status_code == 200
        data = response.json()
        assert "plan" in data
        assert "progress" in data

    @patch('app.api.starter.GetContentPlanByIdUseCase')
    def test_get_content_plan_not_found(self, mock_uc_class, client):
        """Testa obtenção de plano inexistente."""
        from app.shared.exceptions import PlanNotFoundError
        import uuid
        mock_uc = Mock()
        mock_uc.execute.side_effect = PlanNotFoundError("Plan not found")
        mock_uc_class.return_value = mock_uc

        response = client.get(f"/api/starter/content-plan/{uuid.uuid4()}")

        assert response.status_code == 404
    
    @patch('app.api.starter.GenerateDayVariationUseCase')
    def test_generate_day_variation_success(self, mock_uc_class, client):
        """Testa geração de variação de dia."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "newTitle": "New Title",
            "newHook": "New Hook",
            "newScript": ["Line 1", "Line 2"],
            "newCta": "New CTA"
        }
        mock_uc_class.return_value = mock_uc

        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/1/variation")

        assert response.status_code == 200
        data = response.json()
        assert "newTitle" in data

    @patch('app.api.starter.GenerateDayVariationUseCase')
    def test_generate_day_variation_invalid_day(self, mock_uc_class, client):
        """Testa geração de variação com dia inválido."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/0/variation")
        assert response.status_code == 400

    @patch('app.api.starter.GenerateDayVariationUseCase')
    def test_generate_day_variation_not_found(self, mock_uc_class, client):
        """Testa geração de variação de plano inexistente."""
        from app.shared.exceptions import PlanNotFoundError
        import uuid
        mock_plan_id = str(uuid.uuid4())
        mock_uc = Mock()
        mock_uc.execute.side_effect = PlanNotFoundError("Plan not found")
        mock_uc_class.return_value = mock_uc

        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/1/variation")

        assert response.status_code == 404
    
    @patch('app.api.starter.DeleteContentPlanUseCase')
    def test_delete_content_plan_success(self, mock_uc_class, client):
        """Testa exclusão de plano de conteúdo."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        mock_uc = Mock()
        mock_uc.execute.return_value = None
        mock_uc_class.return_value = mock_uc

        response = client.delete(f"/api/starter/content-plan/{mock_plan_id}")

        assert response.status_code == 204

    @patch('app.api.starter.DeleteContentPlanUseCase')
    def test_delete_content_plan_not_found(self, mock_uc_class, client):
        """Testa exclusão de plano inexistente."""
        from app.shared.exceptions import PlanNotFoundError
        import uuid
        mock_plan_id = str(uuid.uuid4())
        mock_uc = Mock()
        mock_uc.execute.side_effect = PlanNotFoundError("Plan not found")
        mock_uc_class.return_value = mock_uc

        response = client.delete(f"/api/starter/content-plan/{mock_plan_id}")

        assert response.status_code == 404
    
    @patch('app.api.starter.GenerateVideoScriptUseCase')
    def test_generate_video_script_success(self, mock_uc_class, client):
        """Testa geração de script de vídeo."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"script": "Test script", "metadata": {}}
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/generate-script?niche=Tech&subniche=AI&duration_minutes=10")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data

    @patch('app.api.starter.GenerateVideoScriptUseCase')
    def test_generate_video_script_error(self, mock_uc_class, client):
        """Testa erro na geração de script."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = Exception("LLM error")
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/generate-script?niche=Tech&subniche=AI")

        assert response.status_code == 500

    @patch('app.api.starter.GenerateVideoTitlesUseCase')
    def test_generate_video_titles_success(self, mock_uc_class, client):
        """Testa geração de títulos de vídeo."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"titles": ["Title 1", "Title 2"], "metadata": {}}
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/generate-titles?topic=AI&niche=Tech&count=5")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    @patch('app.api.starter.GenerateContentIdeasUseCase')
    def test_generate_content_ideas_success(self, mock_uc_class, client):
        """Testa geração de ideias de conteúdo."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"ideas": [{"title": "Idea 1"}], "metadata": {}}
        mock_uc_class.return_value = mock_uc

        response = client.post("/api/starter/generate-ideas?niche=Tech&subniche=AI&count=10")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    @patch('app.api.starter.GetUserLlmConfigsUseCase')
    def test_get_llm_configs_success(self, mock_uc_class, client):
        """Testa obtenção de configurações LLM."""
        mock_uc = Mock()
        mock_uc.execute.return_value = [{"id": "config1", "provider": "openai"}]
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/llm-configs")

        assert response.status_code == 200
        data = response.json()
        assert "configs" in data
        assert "total" in data

    @patch('app.api.starter.GetLlmUsageStatsUseCase')
    def test_get_llm_usage_stats_success(self, mock_uc_class, client):
        """Testa obtenção de estatísticas de uso LLM."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {"total_requests": 100, "total_tokens": 50000}
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/llm-usage?days=30")

        assert response.status_code == 200
        data = response.json()
        assert "stats" in data
        assert "retrieved_at" in data

    @patch('app.api.starter.GetUserContentPlansUseCase')
    def test_get_user_content_plans_success(self, mock_uc_class, client):
        """Testa listagem de planos de conteúdo do usuário (resposta paginada)."""
        mock_uc = Mock()
        mock_uc.execute.return_value = {
            "plans": [],
            "total": 0,
            "limit": 10,
            "offset": 0,
        }
        mock_uc_class.return_value = mock_uc

        response = client.get("/api/starter/content-plan?limit=10")

        assert response.status_code == 200
        data = response.json()
        assert "plans" in data
        assert "total" in data
        assert "limit" in data
        assert "offset" in data


if __name__ == "__main__":
    pytest.main([__file__])
