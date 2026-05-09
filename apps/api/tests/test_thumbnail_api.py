"""
Testes da API Thumbnail (POST /api/thumbnails/generate) — geração via LLM.
"""
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.models.user import User, UserRole

MOCK_THUMB = {
    "video_title": "T",
    "visual_hook": "Close-up de confronto no sertão, poeira, silhuetas de cangaceiros",
    "image_prompt": "Cinematic. zero text. no words.",
    "text_overlay": "A MENTIRA QUE MUDOU TUDO",
    "thumbnail_type": "Curiosidade",
    "emotion": "Tensão",
    "ctr_score": 8.0,
}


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


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_200(mock_llm, client: TestClient):
    """POST retorna N ideias (LLM simulada)."""
    mock_llm.return_value = [dict(MOCK_THUMB, video_title="How Rich People Use Debt") for _ in range(3)]
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "How Rich People Use Debt",
            "variations": 3,
            "script_sample": "O roteiro completo do vídeo aqui para a LLM.",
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
    assert mock_llm.called


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_with_niche(mock_llm, client: TestClient):
    mock_llm.return_value = [MOCK_THUMB, MOCK_THUMB]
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
    call_kw = mock_llm.call_args.kwargs
    assert call_kw.get("niche") == "finanças"


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_passes_script(mock_llm, client: TestClient):
    long_script = "Zé Rufino e Lampião. " * 100
    mock_llm.return_value = [MOCK_THUMB] * 4
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "Cangaço",
            "variations": 4,
            "language": "pt-BR",
            "script_sample": long_script,
        },
    )
    assert response.status_code == 200
    assert mock_llm.call_args.kwargs.get("script") == long_script
    assert mock_llm.call_args.kwargs.get("lang") == "pt"


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_passes_language_hi(mock_llm, client: TestClient):
    mock_llm.return_value = [MOCK_THUMB]
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "Bharat Ki Woh Gupt Sabhyatayein",
            "variations": 1,
            "language": "hi-IN",
            "script_sample": "Yeh video Bharat ki gupt sabhyataon par hai.",
        },
    )
    assert response.status_code == 200
    assert mock_llm.call_args.kwargs.get("lang") == "hi"


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_infers_hi_from_romanized_title(mock_llm, client: TestClient):
    """Sem `language`, título/roteiro em Hinglish deve mapear para lang=hi (overlays não ficam presos em en)."""
    mock_llm.return_value = [MOCK_THUMB]
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "Bharat Ki Woh Gupt Sabhyatayein Jo Raaton Raat Gayab Ho Gayi",
            "variations": 1,
            "script_sample": "Short sample with ki and hai.",
        },
    )
    assert response.status_code == 200
    assert mock_llm.call_args.kwargs.get("lang") == "hi"


@patch("app.services.thumbnail_ideas_llm.generate_thumbnail_ideas_with_llm")
def test_thumbnails_generate_passes_language_fr(mock_llm, client: TestClient):
    mock_llm.return_value = [MOCK_THUMB]
    response = client.post(
        "/api/thumbnails/generate",
        json={
            "video_title": "Test FR",
            "variations": 1,
            "language": "fr-FR",
            "script_sample": "Ceci est un script en français. Vous allez comprendre.",
        },
    )
    assert response.status_code == 200
    assert mock_llm.call_args.kwargs.get("lang") == "fr"


def test_thumbnails_generate_401_without_auth():
    client_no_auth = TestClient(app)
    response = client_no_auth.post(
        "/api/thumbnails/generate",
        json={"video_title": "Test", "variations": 1},
    )
    assert response.status_code == 401
