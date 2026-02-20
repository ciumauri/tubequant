"""Testes de integração para endpoints da API Starter."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
import json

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
    @patch('app.api.starter.StarterService')
    def test_get_niche_by_id_success(self, mock_service_class, mock_auth, client, mock_niche, mock_niche_score):
        """Testa obtenção de niche por ID."""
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niche_not_found(self, mock_service_class, mock_auth, client):
        """Testa niche não encontrado."""
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/999")
        
        assert response.status_code == 404
        assert "Niche not found" in response.json()["detail"]
    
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
    @patch('app.api.starter.StarterService')
    def test_get_niche_subniches_success(self, mock_service_class, mock_auth, client, mock_niche, mock_subniche):
        """Testa obtenção de subnichos de um niche."""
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_niche_subniches_not_found(self, mock_service_class, mock_auth, client):
        """Testa obtenção de subnichos de nicho inexistente."""
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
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
    @patch('app.api.starter.StarterService')
    def test_get_content_plan_status(self, mock_service_class, mock_auth, client):
        """Testa obtenção de status de plano de conteúdo."""
        mock_service = Mock()
        mock_service.get_content_plan_status.return_value = {
            "has_session": True,
            "has_plan": True,
            "session_id": "session123",
            "selected_niche": "1",
            "selected_subniche": "1",
            "last_plan_id": "plan123"
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/content-plan/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["has_plan"] is True
        assert data["has_session"] is True
        assert data["last_plan_id"] == "plan123"
    
    @patch('app.api.starter.UpdateUserProgressUseCase')
    @patch('app.api.starter.StarterService')
    def test_update_plan_progress_success(self, mock_service_class, mock_uc_class, client):
        """Testa atualização de progresso do plano."""
        mock_user_func = app.dependency_overrides.get(get_current_user)
        if mock_user_func:
            mock_user = mock_user_func()
            mock_user_id = mock_user.id
        else:
            from app.models.user import UserRole
            import uuid
            mock_user_id = uuid.uuid4()
            mock_user = User(id=mock_user_id, email="test@example.com", role=UserRole.USER)
            app.dependency_overrides[get_current_user] = lambda: mock_user
        mock_service = Mock()
        mock_plan = Mock()
        mock_plan.user_id = mock_user_id
        mock_service.content_plan_repo.get_by_id.return_value = mock_plan
        mock_uc = Mock()
        mock_uc.execute.return_value = 0.5
        mock_uc_class.return_value = mock_uc
        
        # Mock do progress_list com objetos que têm os atributos corretos
        # O progresso deve ter o step "day1" para que seja encontrado no loop
        from datetime import datetime
        mock_progress = Mock()
        mock_progress.id = 1  # Integer, não Mock
        mock_progress.step = "day1"
        mock_progress.status = "completed"
        # Também precisa ter plan_id para o schema (string)
        mock_progress.plan_id = "plan123"
        mock_progress.user_id = str(mock_user_id)  # String, não UUID
        mock_progress.updated_at = datetime.utcnow()  # datetime
        mock_service.get_plan_progress.return_value = ([mock_progress], 0.5)
        
        # Mock do db para evitar erro ao criar UserProgress
        mock_db = Mock()
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_service.db = mock_db
        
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
    
    @patch('app.api.starter.StarterService')
    def test_classify_video_success(self, mock_service_class, client):
        """Testa classificação de vídeo com sucesso."""
        mock_service = Mock()
        # classify_video retorna uma tupla (niche_id, subniche_id)
        mock_service.classify_video.return_value = (1, 2)
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/classify/video123")
        
        assert response.status_code == 200
        data = response.json()
        assert data["video_id"] == "video123"
        assert data["niche_id"] == 1
        assert data["subniche_id"] == 2
        assert "classified_at" in data
    
    @patch('app.services.starter_service.StarterService.batch_classify_videos')
    def test_batch_classify_videos_success(self, mock_batch_classify, client):
        """Testa classificação em lote com sucesso."""
        # batch_classify_videos retorna um dict {video_id: (niche_id, subniche_id)}
        mock_batch_classify.return_value = {
            "v1": (1, 1),
            "v2": (1, 2),
            "v3": (2, 3)
        }
        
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
    
    @patch('app.api.dependencies.get_current_user')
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_classifier_stats(self, mock_service_class, mock_auth, client):
        """Testa obtenção de estatísticas do classificador."""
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_get_cache_stats(self, mock_service_class, mock_auth, client):
        """Testa obtenção de estatísticas do cache."""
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_clear_cache_all(self, mock_service_class, mock_auth, client):
        """Testa limpeza de todo cache."""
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
    
    @patch('app.api.dependencies.get_current_user')
    @patch('app.api.starter.StarterService')
    def test_clear_cache_pattern(self, mock_service_class, mock_auth, client):
        """Testa limpeza de cache com padrão."""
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
    
    def test_unauthorized_access(self, client):
        """Testa acesso não autorizado."""
        # Teste de acesso não autorizado - remover override de autenticação
        app.dependency_overrides.pop(get_current_user, None)
        
        response = client.get("/api/starter/niches")
        
        # Deve retornar erro de autenticação
        assert response.status_code in [401, 403]
    
    @patch('app.api.starter.StarterService')
    @patch('app.api.starter.GenerateContentPlanUseCase')
    def test_service_error_handling(self, mock_uc_class, mock_service_class, client):
        """Testa tratamento de erros do serviço."""
        mock_uc = Mock()
        mock_uc.execute.side_effect = ValueError("Invalid niche")
        mock_uc_class.return_value = mock_uc
        plan_data = {"niche_id": "999", "period_days": 7}
        response = client.post("/api/starter/content-plan", json=plan_data)
        assert response.status_code in [400, 422]
        if response.status_code == 400:
            assert "Invalid niche" in response.json()["detail"]
    
    @patch('app.api.starter.StarterService')
    def test_internal_server_error(self, mock_service_class, client):
        """Testa tratamento de erro interno do servidor."""
        mock_service = Mock()
        mock_service.classify_video.side_effect = Exception("Database error")
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/classify/video123")
        
        # O erro deve ser capturado e retornar 500
        assert response.status_code == 500
        assert "Database error" in response.json()["detail"] or "Erro ao classificar" in response.json()["detail"]


class TestAdditionalEndpoints:
    """Testes para endpoints adicionais não cobertos."""
    
    @patch('app.api.starter.StarterService')
    def test_get_niche_score_success(self, mock_service_class, client, mock_niche, mock_niche_score):
        """Testa obtenção de score de nicho."""
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service.niche_score_repo.get_latest_by_niche_id.return_value = mock_niche_score
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/1/score")
        
        assert response.status_code == 200
        data = response.json()
        assert "score" in data
        assert data["niche_id"] == 1
    
    @patch('app.api.starter.StarterService')
    def test_get_niche_score_not_found(self, mock_service_class, client):
        """Testa obtenção de score de nicho inexistente."""
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/999/score")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_get_niche_score_no_score(self, mock_service_class, client, mock_niche):
        """Testa obtenção de score quando não há score calculado."""
        mock_service = Mock()
        mock_service.niche_repo.get_by_id.return_value = mock_niche
        mock_service.niche_score_repo.get_latest_by_niche_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/niches/1/score")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_get_subniche_top_outliers_success(self, mock_service_class, client, mock_subniche):
        """Testa obtenção de outliers de subnicho."""
        from app.repositories.video_repository import VideoRepository
        from unittest.mock import patch as mock_patch
        
        mock_service = Mock()
        mock_service.subniche_repo.get_by_id.return_value = mock_subniche
        mock_service_class.return_value = mock_service
        
        mock_video = Mock()
        mock_video.id = "video123"
        mock_video.title = "Test Video"
        mock_video.channel_id = "channel123"
        mock_video.last_vph = 1000.0
        mock_video.total_views = 50000
        mock_video.published_at = datetime.now(timezone.utc)
        mock_video.thumbnail_url = "https://example.com/thumb.jpg"
        
        with mock_patch('app.api.starter.VideoRepository') as mock_video_repo_class:
            mock_video_repo = Mock()
            mock_video_repo.get_recent_outliers.return_value = [mock_video]
            mock_video_repo_class.return_value = mock_video_repo
            
            response = client.get("/api/starter/subniches/1/top-outliers?limit=10&days=30")
            
            assert response.status_code == 200
            data = response.json()
            assert "outliers" in data
            assert "total" in data
    
    @patch('app.api.starter.StarterService')
    def test_get_subniche_top_outliers_not_found(self, mock_service_class, client):
        """Testa obtenção de outliers de subnicho inexistente."""
        mock_service = Mock()
        mock_service.subniche_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/subniches/999/top-outliers")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_get_content_plan_success(self, mock_service_class, client):
        """Testa obtenção de plano de conteúdo."""
        import uuid
        from types import SimpleNamespace
        
        mock_plan_id = str(uuid.uuid4())
        
        # Obter user_id do mock_user do fixture
        mock_user_func = app.dependency_overrides.get(get_current_user)
        if mock_user_func:
            mock_user = mock_user_func()
            mock_user_id = mock_user.id
        else:
            mock_user_id = uuid.uuid4()
        
        # Usar SimpleNamespace para evitar recursão
        mock_plan = SimpleNamespace()
        mock_plan.id = mock_plan_id
        mock_plan.user_id = mock_user_id
        
        mock_service = Mock()
        mock_service.content_plan_repo.get_by_id.return_value = mock_plan
        mock_service.get_plan_progress.return_value = ([], 0.0)
        mock_service_class.return_value = mock_service
        
        response = client.get(f"/api/starter/content-plan/{mock_plan_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert "plan" in data
        assert "progress" in data
    
    @patch('app.api.starter.StarterService')
    def test_get_content_plan_not_found(self, mock_service_class, client):
        """Testa obtenção de plano inexistente."""
        import uuid
        mock_service = Mock()
        mock_service.content_plan_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.get(f"/api/starter/content-plan/{uuid.uuid4()}")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_generate_day_variation_success(self, mock_service_class, client):
        """Testa geração de variação de dia."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        
        mock_service = Mock()
        mock_service.generate_day_variation.return_value = {
            "newTitle": "New Title",
            "newHook": "New Hook",
            "newScript": ["Line 1", "Line 2"],
            "newCta": "New CTA"
        }
        mock_service_class.return_value = mock_service
        
        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/1/variation")
        
        assert response.status_code == 200
        data = response.json()
        assert "newTitle" in data
    
    @patch('app.api.starter.StarterService')
    def test_generate_day_variation_invalid_day(self, mock_service_class, client):
        """Testa geração de variação com dia inválido."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        
        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/0/variation")
        
        assert response.status_code == 400
    
    @patch('app.api.starter.StarterService')
    def test_generate_day_variation_not_found(self, mock_service_class, client):
        """Testa geração de variação de plano inexistente."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        
        mock_service = Mock()
        mock_service.generate_day_variation.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.post(f"/api/starter/content-plan/{mock_plan_id}/days/1/variation")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_delete_content_plan_success(self, mock_service_class, client):
        """Testa exclusão de plano de conteúdo."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        
        mock_service = Mock()
        mock_plan = Mock()
        mock_user_func = app.dependency_overrides.get(get_current_user)
        if mock_user_func:
            mock_user = mock_user_func()
            mock_plan.user_id = mock_user.id
        else:
            mock_plan.user_id = uuid.uuid4()
        mock_service.content_plan_repo.get_by_id.return_value = mock_plan
        mock_service.content_plan_repo.delete = Mock()
        mock_service_class.return_value = mock_service
        
        response = client.delete(f"/api/starter/content-plan/{mock_plan_id}")
        
        assert response.status_code == 204
    
    @patch('app.api.starter.StarterService')
    def test_delete_content_plan_not_found(self, mock_service_class, client):
        """Testa exclusão de plano inexistente."""
        import uuid
        mock_plan_id = str(uuid.uuid4())
        
        mock_service = Mock()
        mock_service.content_plan_repo.get_by_id.return_value = None
        mock_service_class.return_value = mock_service
        
        response = client.delete(f"/api/starter/content-plan/{mock_plan_id}")
        
        assert response.status_code == 404
    
    @patch('app.api.starter.StarterService')
    def test_generate_video_script_success(self, mock_service_class, client):
        """Testa geração de script de vídeo."""
        mock_service = Mock()
        mock_service.generate_video_script.return_value = {
            "script": "Test script",
            "metadata": {}
        }
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/generate-script?niche=Tech&subniche=AI&duration_minutes=10")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
    
    @patch('app.api.starter.StarterService')
    def test_generate_video_script_error(self, mock_service_class, client):
        """Testa erro na geração de script."""
        mock_service = Mock()
        mock_service.generate_video_script.side_effect = Exception("LLM error")
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/generate-script?niche=Tech&subniche=AI")
        
        assert response.status_code == 500
    
    @patch('app.api.starter.StarterService')
    def test_generate_video_titles_success(self, mock_service_class, client):
        """Testa geração de títulos de vídeo."""
        mock_service = Mock()
        mock_service.generate_video_titles.return_value = {
            "titles": ["Title 1", "Title 2"],
            "metadata": {}
        }
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/generate-titles?topic=AI&niche=Tech&count=5")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    @patch('app.api.starter.StarterService')
    def test_generate_content_ideas_success(self, mock_service_class, client):
        """Testa geração de ideias de conteúdo."""
        mock_service = Mock()
        mock_service.generate_content_ideas.return_value = {
            "ideas": [{"title": "Idea 1"}],
            "metadata": {}
        }
        mock_service_class.return_value = mock_service
        
        response = client.post("/api/starter/generate-ideas?niche=Tech&subniche=AI&count=10")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    @patch('app.api.starter.StarterService')
    def test_get_llm_configs_success(self, mock_service_class, client):
        """Testa obtenção de configurações LLM."""
        mock_service = Mock()
        mock_service.get_user_llm_configs.return_value = [
            {"id": "config1", "provider": "openai"}
        ]
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/llm-configs")
        
        assert response.status_code == 200
        data = response.json()
        assert "configs" in data
        assert "total" in data
    
    @patch('app.api.starter.StarterService')
    def test_get_llm_usage_stats_success(self, mock_service_class, client):
        """Testa obtenção de estatísticas de uso LLM."""
        mock_service = Mock()
        mock_service.get_llm_usage_stats.return_value = {
            "total_requests": 100,
            "total_tokens": 50000
        }
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/llm-usage?days=30")
        
        assert response.status_code == 200
        data = response.json()
        assert "stats" in data
        assert "retrieved_at" in data
    
    @patch('app.api.starter.StarterService')
    def test_get_user_content_plans_success(self, mock_service_class, client):
        """Testa listagem de planos de conteúdo do usuário."""
        mock_service = Mock()
        mock_service.get_user_plans.return_value = []
        mock_service_class.return_value = mock_service
        
        response = client.get("/api/starter/content-plan?limit=10")
        
        assert response.status_code == 200
        data = response.json()
        assert "plans" in data
        assert "total" in data


if __name__ == "__main__":
    pytest.main([__file__])
