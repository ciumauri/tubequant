"""Tests for dashboard API endpoints."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import User
from app.core.database import get_db


client = TestClient(app)


@pytest.fixture
def auth_headers(db: Session):
    """Create a test user and return auth headers."""
    # Create test user
    user = User(email="test@example.com", hashed_password="hashed")
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Login to get token
    response = client.post(
        "/api/auth/login",
        data={"username": "test@example.com", "password": "testpass"}
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_get_summary_unauthorized():
    """Test that summary endpoint requires authentication."""
    response = client.get("/api/dashboard/summary")
    assert response.status_code == 401


def test_get_outliers_unauthorized():
    """Test that outliers endpoint requires authentication."""
    response = client.get("/api/dashboard/outliers")
    assert response.status_code == 401


def test_get_outliers_with_filters(auth_headers):
    """Test outliers endpoint with filter parameters."""
    response = client.get(
        "/api/dashboard/outliers?min_vph=1000&max_vph=5000&limit=50",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_get_outlier_titles(auth_headers):
    """Test outlier titles endpoint."""
    response = client.get("/api/dashboard/outliers/titles", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_export_outliers_csv_unauthorized():
    """Test that CSV export requires authentication."""
    response = client.get("/api/dashboard/outliers/export/csv")
    assert response.status_code == 401


def test_get_insights(auth_headers):
    """Test insights endpoint."""
    response = client.get("/api/dashboard/insights", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "total_channels" in data
    assert "total_videos" in data
    assert "total_outliers" in data


def test_get_insights_structure(auth_headers):
    """Test that insights response has correct structure."""
    response = client.get("/api/dashboard/insights", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    
    # Check required fields
    assert "total_channels" in data
    assert "total_videos" in data
    assert "total_outliers" in data
    assert "avg_vph" in data
    assert "top_performing_channel" in data
    assert "fastest_growing_channel" in data
    assert "content_distribution" in data
    assert "category_breakdown" in data
    assert "performance_trends" in data
