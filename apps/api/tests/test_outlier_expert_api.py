"""Testes de POST /api/llm/generate-script (geração monolítica em uma chamada)."""
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def expert_auth_headers(client, db_session):
    from app.core.auth import get_password_hash
    from app.models.user import User, UserRole

    user = User(
        email="expert_pipeline@example.com",
        password_hash=get_password_hash("expert123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()

    response = client.post(
        "/api/auth/login",
        json={"email": "expert_pipeline@example.com", "password": "expert123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_generate_script_single_call_ok(client, expert_auth_headers):
    payload = {
        "niche": "Finanças",
        "subniche": "Independência",
        "topic": "Finanças pessoais",
        "idea_description": "Mostrar que começar tarde ainda funciona",
        "duration_minutes": 12,
        "hook_style": "contra_intuitivo",
        "max_words": 2000,
    }
    body = (
        "[GANCHO]\n"
        + ("palavra " * 600).strip()
        + "\n[DESENVOLVIMENTO]\nctx\n[CONTEÚDO PRINCIPAL]\n"
        + ("mais " * 400).strip()
        + "\n[FECHAMENTO]\nfim\n"
    )

    with patch("app.api.llm.get_llm_service") as mock_get:
        svc = MagicMock()
        svc.generate_content.return_value = {
            "content": body,
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "tokens_used": 900,
            "response_time_ms": 1200,
            "cost_usd": "0.01",
        }
        mock_get.return_value = svc
        response = client.post(
            "/api/llm/generate-script",
            json=payload,
            headers=expert_auth_headers,
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["metadata"]["script_pipeline"] == "single_call"
    assert "expert" not in data["metadata"]
    assert len(data["script"].split()) >= 100


def test_generate_script_requires_auth(client):
    response = client.post(
        "/api/llm/generate-script",
        json={"niche": "X", "subniche": "Y"},
    )
    assert response.status_code == 401
