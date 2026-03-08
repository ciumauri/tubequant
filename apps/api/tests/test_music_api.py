"""
Testes de API para TubeQuant Music — Suno Master Studio.
"""
import uuid
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.user import UserRole


@pytest.fixture
def client():
    """Cliente de teste com usuário autenticado."""
    mock_user = User(
        id=uuid.uuid4(),
        email="music@example.com",
        role=UserRole.USER,
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: Mock()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_generate_audio_prompt_200(client: TestClient):
    """POST /api/music/generate-audio-prompt com body válido retorna 200 e prompt técnico."""
    body = {
        "genre_base": "Lofi Hip Hop",
        "energy": 50,
        "nostalgia": 30,
        "instrumental": True,
    }
    response = client.post("/api/music/generate-audio-prompt", json=body)
    assert response.status_code == 200
    data = response.json()
    assert "prompt" in data
    assert data["instrumental"] is True
    assert "44.1kHz" in data["prompt"]
    assert "Lofi" in data["prompt"] or "lofi" in data["prompt"].lower()
    assert "no vocals" in data["prompt"]


def test_generate_audio_prompt_energy_nostalgia_tags(client: TestClient):
    """Energia > 80 e nostalgia > 70 refletem no prompt."""
    body = {
        "genre_base": "House",
        "energy": 85,
        "nostalgia": 75,
        "instrumental": True,
    }
    response = client.post("/api/music/generate-audio-prompt", json=body)
    assert response.status_code == 200
    prompt = response.json()["prompt"]
    assert "sidechained" in prompt or "driving" in prompt or "high-energy" in prompt
    assert "vintage" in prompt or "1980s" in prompt or "tape" in prompt or "melancholic" in prompt


def test_generate_audio_prompt_422_invalid_energy(client: TestClient):
    """energy fora de 0-100 retorna 422 (validação Pydantic)."""
    response = client.post(
        "/api/music/generate-audio-prompt",
        json={"genre_base": "Jazz", "energy": 101, "nostalgia": 0},
    )
    assert response.status_code == 422


def test_generate_audio_prompt_401_without_auth():
    """Sem autenticação retorna 401."""
    app.dependency_overrides[get_db] = lambda: Mock()
    try:
        no_auth_client = TestClient(app)
        response = no_auth_client.post(
            "/api/music/generate-audio-prompt",
            json={"genre_base": "Jazz", "energy": 50, "nostalgia": 30},
        )
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()
