"""
Testes de API para o módulo de áudio (TTS).
"""
import uuid
from unittest.mock import Mock, patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.api.audio import get_audio_config_service
from app.core.database import get_db
from app.models.user import User
from app.models.user import UserRole


@pytest.fixture
def client():
    """Cliente de teste com usuário autenticado."""
    mock_user = User(
        id=uuid.uuid4(),
        email="audio@example.com",
        role=UserRole.USER,
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: Mock()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_list_providers_200(client: TestClient):
    """GET /api/audio/providers retorna lista de provedores."""
    response = client.get("/api/audio/providers")
    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    providers = data["providers"]
    assert len(providers) >= 4
    ids = [p["id"] for p in providers]
    assert "elevenlabs" in ids
    assert "aws_polly" in ids
    assert "noiz_ai" in ids
    assert "melo_tts" in ids


def test_generate_narration_400_when_no_config(client: TestClient):
    """POST /api/audio/generate-narration sem config de áudio retorna 400."""
    mock_svc = MagicMock()
    mock_svc.get_primary_config_id.return_value = None
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        response = client.post(
            "/api/audio/generate-narration",
            json={"text": "Olá, este é um teste de narração."},
        )
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 400
    assert "Configure" in response.json()["detail"] or "audio" in response.json()["detail"].lower()


def test_generate_narration_200_success(client: TestClient):
    """POST /api/audio/generate-narration com config e mock do use case retorna 200."""
    fake_path = "/tmp/storage/audio/narration_abc123.mp3"
    mock_svc = MagicMock()
    mock_svc.get_primary_config_id.return_value = "cfg-123"
    mock_svc.get_user_audio_credentials.return_value = (
        "elevenlabs",
        {"api_key": "sk-fake-elevenlabs-key"},
        {"voice_id": "pNInz6obpg8ndEao7m8p", "stability": 0.5, "similarity_boost": 0.75},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc

    with patch("app.api.audio._get_use_case") as mock_uc:
        mock_uc.return_value.execute.return_value = fake_path
        try:
            response = client.post(
                "/api/audio/generate-narration",
                json={"text": "Olá, este é um teste de narração."},
            )
        finally:
            app.dependency_overrides.pop(get_audio_config_service, None)

    assert response.status_code == 200
    data = response.json()
    assert "file_path" in data
    assert "download_url" in data
    assert data["provider"] == "elevenlabs"
    assert "/api/audio/download/" in data["download_url"]


def test_generate_narration_422_empty_text(client: TestClient):
    """POST /api/audio/generate-narration com texto vazio retorna 422."""
    mock_svc = MagicMock()
    mock_svc.get_primary_config_id.return_value = "cfg-123"
    mock_svc.get_user_audio_credentials.return_value = (
        "elevenlabs",
        {"api_key": "sk-fake"},
        {"voice_id": "adam"},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        response = client.post(
            "/api/audio/generate-narration",
            json={"text": ""},
        )
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 422
