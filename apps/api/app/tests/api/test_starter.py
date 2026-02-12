"""Testes para endpoints Starter AI."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import User
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore
from app.core.database import get_db


client = TestClient(app)


@pytest.fixture
def test_user(db_session: Session):
    """Create a test user."""
    user = User(
        email="test@example.com",
        role="USER"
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


def get_auth_headers(user: User):
    """Get auth headers for test user."""
    # In a real implementation, you would generate a JWT token
    # For testing purposes, we'll mock the authentication
    return {"X-User-Id": str(user.id)}


class TestStarterEndpoints:
    """Test class for Starter AI endpoints."""

    def test_get_niches_success(self, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting niches with scores."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/niches", headers=headers)
        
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

    def test_get_niches_with_sorting(self, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting niches with sorting parameters."""
        headers = get_auth_headers(test_user)
        
        # Test sorting by score
        response = client.get("/api/starter/niches?sort_by=score&order=desc", headers=headers)
        assert response.status_code == 200
        
        # Test sorting by growth
        response = client.get("/api/starter/niches?sort_by=growth&order=asc", headers=headers)
        assert response.status_code == 200

    def test_get_niche_subniches_success(self, test_user: User, test_niche: Niche, test_subniche: Subniche, test_subniche_score: SubnicheScore):
        """Test getting subniches for a specific niche."""
        headers = get_auth_headers(test_user)
        
        response = client.get(f"/api/starter/niches/{test_niche.id}/subniches", headers=headers)
        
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

    def test_get_niche_subniches_not_found(self, test_user: User):
        """Test getting subniches for non-existent niche."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/niches/999/subniches", headers=headers)
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_subniche_formats_empty(self, test_user: User, test_subniche: Subniche):
        """Test getting formats for subniche with no formats."""
        headers = get_auth_headers(test_user)
        
        response = client.get(f"/api/starter/subniches/{test_subniche.id}/formats", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "formats" in data
        assert "total" in data
        assert data["total"] == 0
        assert len(data["formats"]) == 0

    def test_get_subniche_formats_not_found(self, test_user: User):
        """Test getting formats for non-existent subniche."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/subniches/999/formats", headers=headers)
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_recommendations_success(self, test_user: User, test_niche: Niche, test_niche_score: NicheScore):
        """Test getting recommendations with filters."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/recommendations?goal=income&country=BR&time_available_hours=10", headers=headers)
        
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

    def test_get_recommendations_invalid_goal(self, test_user: User):
        """Test getting recommendations with invalid goal."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/recommendations?goal=invalid", headers=headers)
        
        assert response.status_code == 422  # Validation error

    def test_generate_content_plan_success(self, test_user: User, test_niche: Niche):
        """Test generating a content plan."""
        headers = get_auth_headers(test_user)
        
        plan_data = {
            "niche_id": test_niche.id,
            "period_days": 7,
            "goal": "income",
            "time_available_hours": 5
        }
        
        response = client.post("/api/starter/content-plan", json=plan_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert "plan" in data
        assert "estimated_videos" in data
        assert "difficulty_level" in data
        assert "success_probability" in data
        
        # Check plan structure
        plan = data["plan"]
        assert "id" in plan
        assert "user_id" in plan
        assert "niche_id" in plan
        assert plan["niche_id"] == test_niche.id
        assert "period_days" in plan
        assert plan["period_days"] == 7

    def test_generate_content_plan_invalid_niche(self, test_user: User):
        """Test generating content plan with invalid niche."""
        headers = get_auth_headers(test_user)
        
        plan_data = {
            "niche_id": 999,
            "period_days": 7
        }
        
        response = client.post("/api/starter/content-plan", json=plan_data, headers=headers)
        
        assert response.status_code == 400
        assert "not found" in response.json()["detail"].lower()

    def test_get_user_content_plans_empty(self, test_user: User):
        """Test getting user content plans when none exist."""
        headers = get_auth_headers(test_user)
        
        response = client.get("/api/starter/content-plan", headers=headers)
        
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
        """Test scoring engine calculation."""
        from app.services.starter_service import ScoringEngine
        
        engine = ScoringEngine(db_session)
        score = engine.calculate_niche_score(test_niche.id)
        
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
