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


@patch("app.api.audio.get_hidden_audio_provider_ids", return_value=set())
def test_list_providers_200(mock_hidden, client: TestClient):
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
    assert "kokoro" in ids
    polly = next(p for p in providers if p["id"] == "aws_polly")
    assert polly.get("voices_dynamic") is True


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


def test_test_audio_200_success(client: TestClient):
    """POST /api/audio/test-audio com credenciais e voice_id retorna 200 e download_url."""
    fake_path = "/tmp/storage/audio/narration_test123.mp3"
    with patch("app.api.audio._get_use_case") as mock_uc:
        mock_uc.return_value.execute.return_value = fake_path
        response = client.post(
            "/api/audio/test-audio",
            json={
                "provider_id": "elevenlabs",
                "credentials": {"api_key": "sk-fake-key"},
                "voice_id": "pNInz6obpg8ndEao7m8p",
                "model_id": "eleven_multilingual_v2",
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert "file_path" in data
    assert "download_url" in data
    assert data["provider"] == "elevenlabs"
    assert "/api/audio/download/" in data["download_url"]


def test_test_audio_400_missing_voice_id(client: TestClient):
    """POST /api/audio/test-audio sem voice_id para ElevenLabs retorna 400."""
    response = client.post(
        "/api/audio/test-audio",
        json={
            "provider_id": "elevenlabs",
            "credentials": {"api_key": "sk-fake"},
            "voice_id": "",
        },
    )
    assert response.status_code == 400
    assert "voice_id" in response.json()["detail"].lower()


def test_test_audio_200_aws_polly(client: TestClient):
    """POST /api/audio/test-audio com aws_polly retorna 200 e download_url."""
    fake_path = "/tmp/storage/audio/narration_polly_test.mp3"
    with patch("app.api.audio._get_use_case") as mock_uc:
        mock_uc.return_value.execute.return_value = fake_path
        response = client.post(
            "/api/audio/test-audio",
            json={
                "provider_id": "aws_polly",
                "credentials": {"access_key": "AKIAFAKE", "secret_key": "secret", "region": "us-east-1"},
                "voice_id": "Camila",
                "voice_settings": {"engine": "neural"},
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "aws_polly"
    assert "download_url" in data


def test_test_audio_400_aws_polly_missing_creds(client: TestClient):
    """POST /api/audio/test-audio para aws_polly sem secret_key retorna 400."""
    response = client.post(
        "/api/audio/test-audio",
        json={
            "provider_id": "aws_polly",
            "credentials": {"access_key": "AKIAFAKE"},
            "voice_id": "Camila",
        },
    )
    assert response.status_code == 400
    assert "secret_key" in response.json()["detail"].lower() or "obrigatório" in response.json()["detail"].lower()


def test_generate_narration_async_200_returns_task_id(client: TestClient):
    """POST /api/audio/generate-narration-async retorna task_id e status_url."""
    mock_svc = MagicMock()
    mock_svc.get_primary_config_id.return_value = "cfg-456"
    mock_svc.get_user_audio_credentials.return_value = (
        "elevenlabs",
        {"api_key": "sk-fake"},
        {"voice_id": "adam"},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    # Impede o worker de rodar (evita DB sem tabela narration_tasks)
    with patch("app.api.audio._run_narration_background"):
        try:
            response = client.post(
                "/api/audio/generate-narration-async",
                json={"text": "Long text for async narration. " * 10},
            )
        finally:
            app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert "status_url" in data
    assert "/api/audio/status/" in data["status_url"]
    assert data["task_id"] in data["status_url"]


def test_generate_narration_async_400_when_no_config(client: TestClient):
    """POST /api/audio/generate-narration-async sem config retorna 400."""
    mock_svc = MagicMock()
    mock_svc.get_primary_config_id.return_value = None
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        response = client.post(
            "/api/audio/generate-narration-async",
            json={"text": "Some text."},
        )
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 400


def test_narration_status_200_returns_progress(client: TestClient):
    """GET /api/audio/status/{task_id} retorna status e progress quando tarefa existe."""
    from app.models.narration_task import NarrationTask

    mock_user_id = uuid.uuid4()
    mock_user = User(
        id=mock_user_id,
        email="status@example.com",
        role=UserRole.USER,
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user

    task_id = uuid.uuid4()
    mock_task = NarrationTask(
        id=task_id,
        user_id=mock_user_id,
        status="processing",
        progress=45,
        total_chunks=10,
        current_step="Gerando parte 5 de 10...",
    )

    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_filter = MagicMock()
    mock_filter.first.return_value = mock_task
    mock_query.filter.return_value = mock_filter
    mock_db.query.return_value = mock_query
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/api/audio/status/{task_id}")
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == str(task_id)
    assert data["status"] == "processing"
    assert data["progress"] == 45
    assert data["total_chunks"] == 10
    assert "Gerando parte 5" in (data.get("current_step") or "")


def test_narration_status_404_when_task_not_found(client: TestClient):
    """GET /api/audio/status/{task_id} retorna 404 quando tarefa não existe ou é de outro usuário."""
    from app.models.narration_task import NarrationTask

    mock_user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        role=UserRole.USER,
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.filter.return_value.first.return_value = None
    mock_db.query.return_value = mock_query
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/api/audio/status/{uuid.uuid4()}")
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 404
    assert "não encontrada" in response.json()["detail"].lower() or "not found" in response.json()["detail"].lower()


def test_list_noiz_voices_200(client: TestClient):
    """GET /api/audio/noiz/voices com config Noiz.ai retorna vozes da API."""
    mock_svc = MagicMock()
    mock_svc.get_user_audio_credentials.return_value = (
        "noiz_ai",
        {"api_key": "noiz-key-test"},
        {},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    fake_voices = [
        {"id": "883b6b7c", "name": "The Mentor (Alex)", "type": "built-in"},
        {"id": "abc12345", "name": "My Clone", "type": "custom"},
    ]
    try:
        with patch("app.api.audio.fetch_all_noiz_voices", return_value=fake_voices):
            response = client.get("/api/audio/noiz/voices?config_id=cfg-noiz-1")
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["voices"]) == 2
    assert data["voices"][0]["id"] == "883b6b7c"


def test_list_noiz_voices_400_wrong_provider(client: TestClient):
    """GET /api/audio/noiz/voices com config ElevenLabs retorna 400."""
    mock_svc = MagicMock()
    mock_svc.get_user_audio_credentials.return_value = (
        "elevenlabs",
        {"api_key": "sk-x"},
        {"voice_id": "adam"},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        response = client.get("/api/audio/noiz/voices?config_id=cfg-el")
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 400
    assert "noiz" in response.json()["detail"].lower()


def test_list_noiz_voices_401_from_provider(client: TestClient):
    """GET /api/audio/noiz/voices quando a API Noiz recusa a chave retorna 401."""
    from app.audio.domain import AudioProviderError

    mock_svc = MagicMock()
    mock_svc.get_user_audio_credentials.return_value = (
        "noiz_ai",
        {"api_key": "bad-key"},
        {},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        with patch(
            "app.api.audio.fetch_all_noiz_voices",
            side_effect=AudioProviderError("inválida", provider="noiz_ai", status_code=401),
        ):
            response = client.get("/api/audio/noiz/voices?config_id=cfg-n")
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 401


def test_list_polly_voices_200(client: TestClient):
    """GET /api/audio/polly/voices com config AWS Polly retorna vozes do catálogo."""
    mock_svc = MagicMock()
    mock_svc.get_user_audio_credentials.return_value = (
        "aws_polly",
        {"access_key": "AKIA", "secret_key": "secret", "region": "us-east-1"},
        {},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    fake = {
        "voices": [
            {
                "id": "Camila",
                "name": "Camila (pt-BR, Female)",
                "language_code": "pt-BR",
                "supported_engines": ["neural", "standard"],
            },
        ],
        "engines": [{"id": "neural", "name": "Neural"}],
        "total": 1,
    }
    try:
        with patch("app.api.audio.fetch_all_polly_voices", return_value=fake):
            response = client.get("/api/audio/polly/voices?config_id=cfg-polly-1")
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["voices"]) == 1
    assert data["voices"][0]["id"] == "Camila"
    assert data["engines"][0]["id"] == "neural"


def test_list_polly_voices_400_wrong_provider(client: TestClient):
    """GET /api/audio/polly/voices com config Noiz retorna 400."""
    mock_svc = MagicMock()
    mock_svc.get_user_audio_credentials.return_value = (
        "noiz_ai",
        {"api_key": "x"},
        {},
    )
    app.dependency_overrides[get_audio_config_service] = lambda: mock_svc
    try:
        response = client.get("/api/audio/polly/voices?config_id=cfg-n")
    finally:
        app.dependency_overrides.pop(get_audio_config_service, None)
    assert response.status_code == 400
    detail = response.json()["detail"].lower()
    assert "polly" in detail or "aws" in detail
