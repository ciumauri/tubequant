"""Testes do pipeline Expert via única rota pública: POST /api/llm/generate-script."""
from unittest.mock import patch

import pytest

from app.use_cases.generate_outlier_script_expert import DEFAULT_OUTLINE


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


def _expert_execute_result():
    outlier = (
        "90% das pessoas que ficam milionárias depois dos 40 começaram com dívidas."
    )
    sections = {
        "hook": outlier + " " + " ".join([f"w{i}" for i in range(220)]) + " mas e agora?",
        "contexto": " ".join([f"c{i}" for i in range(280)]) + " mas então?",
        "introdução_do_outlier": " ".join([f"o{i}" for i in range(280)]) + " e se não?",
        "escalada_de_tensão": " ".join([f"t{i}" for i in range(300)]) + " mas será?",
        "ponto_de_virada": " ".join([f"v{i}" for i in range(270)]) + " porém?",
        "lição": " ".join([f"l{i}" for i in range(260)]) + " mas?",
        "conclusão": " ".join([f"e{i}" for i in range(220)]) + " e dai?",
        "cta": " ".join([f"a{i}" for i in range(140)]) + " será?",
    }
    script = "\n\n".join(sections[k] for k in sections)
    wc = len(script.split())
    return {
        "status": "success",
        "script": script,
        "word_count": wc,
        "topic": "Finanças pessoais",
        "outlier": outlier,
        "title": "Título A",
        "titles": ["T1", "T2", "T3", "T4", "T5"],
        "hook": "Gancho curto.",
        "outline": DEFAULT_OUTLINE,
        "sections": sections,
        "validation": {
            "word_count_ok": 1900 <= wc <= 2100,
            "word_count": wc,
            "outlier_in_first_20_percent": True,
            "missing_tension_sections": [],
            "repetition_guard_used_ideas_count": 5,
        },
        "state": {"topic": "Finanças pessoais", "outlier": outlier},
        "state_json": "{}",
    }


def test_generate_script_uses_expert_pipeline_ok(client, expert_auth_headers):
    payload = {
        "niche": "Finanças",
        "subniche": "Independência",
        "topic": "Finanças pessoais",
        "idea_description": "Mostrar que começar tarde ainda funciona",
        "duration_minutes": 12,
        "hook_style": "contra_intuitivo",
        "max_words": 2000,
    }

    with patch(
        "app.use_cases.generate_outlier_script_expert.GenerateOutlierScriptExpertUseCase.execute",
        return_value=_expert_execute_result(),
    ):
        response = client.post(
            "/api/llm/generate-script",
            json=payload,
            headers=expert_auth_headers,
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["metadata"]["script_pipeline"] == "expert"
    assert "expert" in data["metadata"]
    assert data["metadata"]["expert"]["outlier"]
    assert len(data["script"].split()) >= 1900


def test_generate_script_requires_auth(client):
    response = client.post(
        "/api/llm/generate-script",
        json={"niche": "X", "subniche": "Y"},
    )
    assert response.status_code == 401
