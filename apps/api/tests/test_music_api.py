"""
Testes de API para TubeQuant Music — Suno Master Studio.
"""
import uuid
from unittest.mock import Mock, patch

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


def test_generate_music_kit_200_returns_tracks_and_txt(client: TestClient):
    """POST /api/music/generate-music-kit com mock do use case retorna tracks, youtube_ready_txt, seo_txt.
    Mock obrigatório para não chamar API Suno (evita travamento/timeout)."""
    fake_result = {
        "tracks": [{"title": "Fake Track", "audio_url": "https://example.com/1.mp3", "duration": 180}],
        "youtube_ready_txt": "🚀 Mix 2026 - Lofi\n\n...",
        "seo_txt": "TÍTULO SUGERIDO\n...",
        "task_ids": ["task-1"],
    }
    with patch("app.api.music.settings") as mock_settings:
        mock_settings.suno_api_key = "fake-key"
        mock_settings.suno_callback_url = "https://example.com/cb"
        with patch("app.api.music.GenerateMusicKitUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = fake_result
            response = client.post(
                "/api/music/generate-music-kit",
                json={"genre_base": "Lofi", "num_tracks": 2, "album_title": "Test Album"},
            )
    assert response.status_code == 200
    data = response.json()
    assert "tracks" in data
    assert "youtube_ready_txt" in data
    assert "seo_txt" in data
    assert "id" in data
    assert data["id"]  # uuid do kit persistido


def test_list_music_kits_200_empty(client: TestClient):
    """GET /api/music/kits retorna 200 e lista de kits (vazia com mock db)."""
    mock_db = Mock()
    mock_query = Mock()
    mock_filter = Mock()
    mock_order = Mock()
    mock_limit = Mock()
    mock_limit.all.return_value = []
    mock_order.limit.return_value = mock_limit
    mock_filter.order_by.return_value = mock_order
    mock_query.filter.return_value = mock_filter
    mock_db.query.return_value = mock_query
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        response = client.get("/api/music/kits")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 200
    data = response.json()
    assert "kits" in data
    assert data["kits"] == []


def test_generate_music_200_with_wait_mocked(client: TestClient):
    """POST /api/music/generate com wait=true usa mock do SunoClient para não travar (sem chamada real)."""
    with patch("app.api.music.settings") as mock_settings:
        mock_settings.suno_api_key = "fake-key"
        mock_settings.suno_callback_url = "https://example.com/cb"
        with patch("app.api.music.SunoClient") as mock_client_class:
            mock_client_class.return_value.create_task.return_value = "task-123"
            mock_client_class.return_value.wait_for_completion.return_value = {
                "status": "SUCCESS",
                "suno_data": [
                    {"title": "Track 1", "audio_url": "https://ex.com/1.mp3", "image_url": "https://ex.com/1.jpg", "duration": 120},
                    {"title": "Track 2", "audio_url": "https://ex.com/2.mp3", "image_url": "https://ex.com/2.jpg", "duration": 130},
                ],
            }
            response = client.post(
                "/api/music/generate",
                json={"genre_base": "Lofi", "instrumental": True, "wait": True},
            )
    assert response.status_code == 200
    data = response.json()
    assert data.get("task_id") == "task-123"
    assert data.get("status") == "SUCCESS"
    assert len(data.get("tracks", [])) == 2


def test_build_kit_zip_200_returns_zip(client: TestClient):
    """POST /api/music/build-kit-zip retorna application/zip com YOUTUBE_READY e SEO (mock de download)."""
    import zipfile
    import io
    # ZIP mínimo: só os .txt (evita chamar URLs reais)
    with patch("app.api.music.build_kit_zip") as mock_build:
        fake_zip = io.BytesIO()
        with zipfile.ZipFile(fake_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("YOUTUBE_READY.txt", b"Descricao viral")
            zf.writestr("SEO.txt", b"Titulo e tags")
        mock_build.return_value = fake_zip.getvalue()
        response = client.post(
            "/api/music/build-kit-zip",
            json={
                "tracks": [{"title": "A", "audio_url": "https://example.com/a.mp3"}],
                "youtube_ready_txt": "Descricao viral",
                "seo_txt": "Titulo e tags",
                "album_title": "Meu Album",
            },
        )
    assert response.status_code == 200
    assert response.headers.get("content-type", "").startswith("application/zip")
    assert "attachment" in (response.headers.get("content-disposition") or "")
    assert ".zip" in (response.headers.get("content-disposition") or "")
    assert len(response.content) > 0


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
