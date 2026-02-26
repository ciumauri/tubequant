"""Testes para endpoints Starter AI."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import User, UserRole
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore
from app.core.database import get_db
from app.api.dependencies import get_current_user


client = TestClient(app)


@pytest.fixture
def auth_client(client, db_session, test_user):
    """Client com get_current_user mockado para retornar test_user."""
    def override_get_current_user():
        return test_user
    app.dependency_overrides[get_current_user] = override_get_current_user
    yield client
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def test_user(db_session: Session):
    """Create a test user."""
    user = User(
        email="test@example.com",
        role=UserRole.USER
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_niche(db_session: Session):
    """Create a test niche."""
    niche = Niche(
        name="Tecnologia",
        category="Technology",
        description="Niche about technology"
    )
    db_session.add(niche)
    db_session.commit()
    db_session.refresh(niche)
    return niche


@pytest.fixture
def test_subniche(db_session: Session, test_niche: Niche):
    """Create a test subniche."""
    subniche = Subniche(
        niche_id=test_niche.id,
        name="Programação",
        description="Programming tutorials"
    )
    db_session.add(subniche)
    db_session.commit()
    db_session.refresh(subniche)
    return subniche


@pytest.fixture
def test_niche_score(db_session: Session, test_niche: Niche):
    """Create a test niche score."""
    score = NicheScore(
        niche_id=test_niche.id,
        score=75.5,
        competition_score=40.0,
        growth_score=80.0,
        monetization_score=70.0,
        outlier_rate=15.0,
        avg_vph=5000.0
    )
    db_session.add(score)
    db_session.commit()
    db_session.refresh(score)
    return score


@pytest.fixture
def test_subniche_score(db_session: Session, test_subniche: Subniche):
    """Create a test subniche score."""
    score = SubnicheScore(
        subniche_id=test_subniche.id,
        score=85.0,
        competition_score=35.0,
        growth_score=90.0,
        monetization_score=80.0,
        outlier_rate=20.0,
        avg_vph=6000.0
    )
    db_session.add(score)
    db_session.commit()
    db_session.refresh(score)
    return score


class TestStarterEndpoints:
    """Test class for Starter AI endpoints."""

    def test_get_niches_success(self, auth_client, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting niches with scores."""
        response = auth_client.get("/api/starter/niches")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "niches" in data
        assert "total" in data
        assert len(data["niches"]) > 0
        
        # Check niche structure
        niche = data["niches"][0]
        assert "id" in niche
        assert "name" in niche
        assert "score" in niche
        assert "competition_score" in niche
        assert "growth_score" in niche
        assert "monetization_score" in niche

    def test_get_niches_with_sorting(self, auth_client, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting niches with sorting parameters."""
        response = auth_client.get("/api/starter/niches?sort_by=score&order=desc")
        assert response.status_code == 200
        response = auth_client.get("/api/starter/niches?sort_by=growth&order=asc")
        assert response.status_code == 200

    def test_get_niche_subniches_success(self, auth_client, test_user: User, test_niche: Niche, test_subniche: Subniche, test_subniche_score: SubnicheScore):
        """Test getting subniches for a specific niche."""
        response = auth_client.get(f"/api/starter/niches/{test_niche.id}/subniches")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "subniches" in data
        assert "total" in data
        assert len(data["subniches"]) > 0
        
        # Check subniche structure
        subniche = data["subniches"][0]
        assert "id" in subniche
        assert "name" in subniche
        assert "niche_id" in subniche
        assert "score" in subniche

    def test_get_niche_subniches_not_found(self, auth_client, test_user: User):
        """Test getting subniches for non-existent niche."""
        response = auth_client.get("/api/starter/niches/999/subniches")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_subniche_formats_empty(self, auth_client, test_user: User, test_subniche: Subniche):
        """Test getting formats for subniche with no formats."""
        response = auth_client.get(f"/api/starter/subniches/{test_subniche.id}/formats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "formats" in data
        assert "total" in data
        assert data["total"] == 0
        assert len(data["formats"]) == 0

    def test_get_subniche_formats_not_found(self, auth_client, test_user: User):
        """Test getting formats for non-existent subniche."""
        response = auth_client.get("/api/starter/subniches/999/formats")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_recommendations_success(self, auth_client, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting recommendations with filters."""
        response = auth_client.get("/api/starter/recommendations?goal=income&country=BR&time_available_hours=10")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "niches" in data
        assert "subniches" in data
        assert "total_results" in data
        assert "filters_applied" in data
        
        # Check filters applied
        filters = data["filters_applied"]
        assert filters["goal"] == "income"
        assert filters["country"] == "BR"
        assert filters["time_available_hours"] == 10

    def test_get_recommendations_invalid_goal(self, auth_client, test_user: User):
        """Test getting recommendations with invalid goal."""
        response = auth_client.get("/api/starter/recommendations?goal=invalid")
        assert response.status_code == 422  # Validation error

    def test_generate_content_plan_success(self, auth_client, test_user: User, test_niche: Niche):
        """Test generating a content plan. API uses niche_id as niche name (get_by_name)."""
        plan_data = {
            "niche_id": test_niche.name,
            "period_days": 7,
            "goal": "income",
            "time_available_hours": 5
        }
        response = auth_client.post("/api/starter/content-plan", json=plan_data)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"
        data = response.json()
        
        assert "plan" in data
        assert "estimated_videos" in data
        assert "difficulty_level" in data
        assert "success_probability" in data
        
        # Check plan structure
        plan = data["plan"]
        assert "id" in plan
        assert "user_id" in plan
        assert "period_days" in plan
        assert plan["period_days"] == 7

    def test_generate_content_plan_invalid_niche(self, auth_client, test_user: User):
        """Test generating content plan with invalid niche."""
        plan_data = {"niche_id": "999", "period_days": 7}
        response = auth_client.post("/api/starter/content-plan", json=plan_data)
        assert response.status_code in (400, 404)
        detail = response.json().get("detail", "")
        if isinstance(detail, list):
            detail = detail[0].get("msg", "") if detail else ""
        assert "not found" in detail.lower() or "invalid" in detail.lower() or response.status_code == 400

    def test_get_user_content_plans_empty(self, auth_client, test_user: User):
        """Test getting user content plans when none exist."""
        response = auth_client.get("/api/starter/content-plan")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "plans" in data
        assert "total" in data
        assert data["total"] == 0
        assert len(data["plans"]) == 0

    def test_unauthorized_access(self):
        """Test that endpoints require authentication."""
        # Test without auth headers
        response = client.get("/api/starter/niches")
        assert response.status_code == 401
        
        response = client.get("/api/starter/recommendations")
        assert response.status_code == 401
        
        response = client.post("/api/starter/content-plan", json={})
        assert response.status_code == 401


class TestStarterService:
    """Test class for StarterService business logic."""

    def test_scoring_engine_calculation(self, db_session: Session, test_niche: Niche):
        """Test scoring engine calculation (ScoringEngine do domínio Starter)."""
        from app.services.starter_service import StarterService

        service = StarterService(db_session)
        score = service.scoring_engine.calculate_niche_score(test_niche.id)

        assert isinstance(score, float)
        assert 0 <= score <= 100

    def test_starter_service_recommendations(self, db_session: Session, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test starter service recommendations."""
        from app.services.starter_service import StarterService
        
        service = StarterService(db_session)
        niches, subniches = service.get_recommendations(
            goal="income",
            country="BR",
            time_available_hours=10
        )
        
        assert isinstance(niches, list)
        assert isinstance(subniches, list)
        
        if niches:
            niche = niches[0]
            assert hasattr(niche, 'score')
            assert hasattr(niche, 'name')


if __name__ == "__main__":
    pytest.main([__file__])
