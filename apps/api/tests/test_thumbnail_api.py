"""
Testes da API Thumbnail Prompt Engine (POST /api/thumbnails/generate).
"""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.models.user import User, UserRole


@pytest.fixture
def client():
    """Cliente com usuário autenticado."""
    mock_user = User(
        id=uuid.uuid4(),
        email="thumb@example.com",
        role=UserRole.USER,
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    yield TestClient(app)
    app.dependency_overrides.pop(get_current_user, None)


def test_thumbnails_generate_200(client: TestClient):
    """POST /api/thumbnails/generate retorna variações com visual_hook, image_prompt, text_overlay."""
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "How Rich People Use Debt",
            "variations": 3,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["video_title"] == "How Rich People Use Debt"
    assert "thumbnails" in data
    thumbnails = data["thumbnails"]
    assert len(thumbnails) == 3
    for t in thumbnails:
        assert "visual_hook" in t
        assert "image_prompt" in t
        assert "text_overlay" in t
        assert "ZERO text" in t["image_prompt"] or "zero text" in t["image_prompt"].lower()


def test_thumbnails_generate_with_niche(client: TestClient):
    """POST aceita niche opcional."""
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "Test",
            "niche": "finanças",
            "variations": 2,
        },
    )
    assert response.status_code == 200
    assert len(response.json()["thumbnails"]) == 2


def test_thumbnails_generate_401_without_auth():
    """POST sem autenticação retorna 401."""
    client_no_auth = TestClient(app)
    response = client_no_auth.post(
        "/api/thumbnails/generate",
        json={"video_title": "Test", "variations": 1},
    )
    assert response.status_code == 401
