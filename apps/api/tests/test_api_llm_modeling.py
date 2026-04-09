"""
Testes dos endpoints de modelagem de conteúdo:
  - POST /api/llm/generate-script  (pipeline expert único)
  - POST /api/llm/generate-titles  (com e sem referência)
  - POST /api/llm/ctr-advisor
"""
import uuid
from unittest.mock import MagicMock, Mock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app
from app.models.user import User, UserRole

try:
    from app.api.dependencies import get_current_user
except ImportError:
    from app.core.auth import get_current_user


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def client():
    mock_user = User(id=uuid.uuid4(), email="test@example.com", role=UserRole.USER)
    mock_db = Mock()
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def mock_llm_service():
    with patch("app.api.llm.get_llm_service") as mock:
        service = MagicMock()
        mock.return_value = service
        yield service


def _script_response(content: str = "[GANCHO]\nok\n[DESENVOLVIMENTO]\nok\n[CONTEÚDO PRINCIPAL]\nok\n[FECHAMENTO]\nok"):
    return {"content": content, "tokens_used": 150, "cost_usd": "0.001", "provider": "gemini", "model": "gemini-2.5-flash"}


def _fake_expert_execute_return():
    script = ("palavra " * 1950).strip() + " mas e agora?"
    wc = len(script.split())
    outlier = "90% das pessoas que ficam milionárias depois dos 40."
    return {
        "status": "success",
        "script": outlier + " " + script,
        "word_count": wc + len(outlier.split()),
        "outlier": outlier,
        "title": "T",
        "titles": ["T1", "T2", "T3", "T4", "T5"],
        "hook": "H",
        "outline": ["Hook", "Contexto"],
        "sections": {"hook": "a"},
        "validation": {
            "word_count_ok": True,
            "word_count": wc + len(outlier.split()),
            "outlier_in_first_20_percent": True,
            "missing_tension_sections": [],
            "repetition_guard_used_ideas_count": 1,
        },
        "state": {},
        "state_json": "{}",
    }


# ---------------------------------------------------------------------------
# generate-script (único caminho: pipeline expert)
# ---------------------------------------------------------------------------

class TestGenerateScriptExpert:
    @patch("app.use_cases.generate_outlier_script_expert.GenerateOutlierScriptExpertUseCase.execute")
    def test_generate_script_retorna_pipeline_expert(self, mock_ex, client, mock_llm_service):
        mock_ex.return_value = _fake_expert_execute_return()
        response = client.post("/api/llm/generate-script", json={"niche": "finanças", "subniche": "investimentos"})
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["metadata"]["script_pipeline"] == "expert"
        assert data["metadata"]["modeled"] is False
        mock_ex.assert_called_once()

    @patch("app.use_cases.generate_outlier_script_expert.GenerateOutlierScriptExpertUseCase.execute")
    def test_generate_script_reference_vai_para_objective(self, mock_ex, client, mock_llm_service):
        mock_ex.return_value = _fake_expert_execute_return()
        ref = "Como perdi R$50k na bolsa"
        response = client.post(
            "/api/llm/generate-script",
            json={
                "niche": "finanças",
                "subniche": "investimentos",
                "reference_video_title": ref,
                "hook_style": "negativo",
            },
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["metadata"]["modeled"] is True
        assert data["metadata"]["reference_video_title"] == ref
        assert data["metadata"]["hook_style"] == "negativo"
        call_kw = mock_ex.call_args.kwargs
        assert ref in call_kw["objective"]

    @pytest.mark.parametrize("hook_style", ["negativo", "descoberta", "contra_intuitivo", "beneficio", "pergunta"])
    @patch("app.use_cases.generate_outlier_script_expert.GenerateOutlierScriptExpertUseCase.execute")
    def test_generate_script_aceita_estilos_de_gancho(self, mock_ex, client, mock_llm_service, hook_style):
        mock_ex.return_value = _fake_expert_execute_return()
        resp = client.post(
            "/api/llm/generate-script",
            json={
                "niche": "n",
                "subniche": "s",
                "reference_video_title": "Ref",
                "hook_style": hook_style,
            },
        )
        assert resp.status_code == status.HTTP_200_OK, f"Falhou para hook_style={hook_style}"
        assert mock_ex.call_args.kwargs["hook_style"] == hook_style

    def test_generate_script_sem_auth_retorna_401(self, client):
        app.dependency_overrides.clear()
        tc = TestClient(app)
        resp = tc.post("/api/llm/generate-script", json={"niche": "n", "subniche": "s"})
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ---------------------------------------------------------------------------
# generate-titles
# ---------------------------------------------------------------------------

class TestGenerateTitlesWithModeling:
    def test_generate_titles_sem_referencia_usa_prompt_padrao(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "1. Título A\n2. Título B\n3. Título C",
            "tokens_used": 50, "cost_usd": "0.0005", "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/generate-titles", json={"topic": "investimentos", "niche": "finanças"})
        assert response.status_code == status.HTTP_200_OK
        prompt = mock_llm_service.generate_content.call_args.kwargs["prompt"]
        assert "MODELAGEM" not in prompt
        assert response.json()["metadata"]["modeled"] is False

    def test_generate_titles_com_referencia_injeta_modelagem_de_titulo(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "1. Título Modelado A\n2. Título Modelado B",
            "tokens_used": 80, "cost_usd": "0.0008", "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/generate-titles", json={
            "topic": "investimentos",
            "niche": "finanças",
            "reference_video_title": "Como perdi R$50k na bolsa",
        })
        assert response.status_code == status.HTTP_200_OK
        prompt = mock_llm_service.generate_content.call_args.kwargs["prompt"]
        assert "Como perdi R$50k na bolsa" in prompt
        assert "MODELAGEM" in prompt
        assert response.json()["metadata"]["modeled"] is True


# ---------------------------------------------------------------------------
# ctr-advisor
# ---------------------------------------------------------------------------

_VALID_CTR_JSON = (
    '{"score": 78, "clarity": 8, "curiosity": 7, "emotion": 6,'
    '"improved_title": "Como NUNCA Mais Perder Dinheiro",'
    '"thumbnail_concept": "Gráfico caindo com seta vermelha",'
    '"thumbnail_text": "ERRO FATAL",'
    '"feedback": "Título com forte apelo emocional."}'
)


class TestCTRAdvisor:
    def test_ctr_advisor_retorna_resposta_valida(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": _VALID_CTR_JSON, "tokens_used": 150, "cost_usd": "0.0015",
            "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/ctr-advisor", json={
            "title": "Como perder menos dinheiro na bolsa",
            "niche": "finanças",
        })
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert 0 <= data["score"] <= 100
        assert 0 <= data["clarity"] <= 10
        assert 0 <= data["curiosity"] <= 10
        assert 0 <= data["emotion"] <= 10
        assert len(data["improved_title"]) > 0
        assert len(data["thumbnail_text"].split()) <= 3
        assert len(data["feedback"]) > 0

    def test_ctr_advisor_lida_com_json_em_markdown(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": f"```json\n{_VALID_CTR_JSON}\n```",
            "tokens_used": 100, "cost_usd": "0.001",
            "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/ctr-advisor", json={"title": "Título qualquer", "niche": "finanças"})
        assert response.status_code == status.HTTP_200_OK
        # score é calculado a partir de clarity+curiosity+emotion: (8+7+6)/3*10 = 70
        assert response.json()["score"] == 70

    def test_ctr_advisor_fallback_quando_llm_retorna_texto_livre(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "Este título é razoável mas pode melhorar.",
            "tokens_used": 50, "cost_usd": "0.0005",
            "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/ctr-advisor", json={"title": "Título qualquer", "niche": "finanças"})
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["score"] == 50  # valor neutro do fallback

    def test_ctr_advisor_requer_titulo_e_niche(self, client, mock_llm_service):
        resp = client.post("/api/llm/ctr-advisor", json={"title": "Só o título"})
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_ctr_advisor_titulo_muito_curto_retorna_422(self, client, mock_llm_service):
        resp = client.post("/api/llm/ctr-advisor", json={"title": "ab", "niche": "finanças"})
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_ctr_advisor_sem_auth_retorna_401(self):
        app.dependency_overrides.clear()
        tc = TestClient(app)
        resp = tc.post("/api/llm/ctr-advisor", json={"title": "Título", "niche": "finanças"})
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_ctr_advisor_clampeia_valores_fora_do_range(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": '{"score": 150, "clarity": 15, "curiosity": -1, "emotion": 8,'
                       '"improved_title": "Título", "thumbnail_concept": "C", "thumbnail_text": "TEXTO", "feedback": "F."}',
            "tokens_used": 100, "cost_usd": "0.001",
            "provider": "gemini", "model": "gemini-2.5-flash"
        }
        response = client.post("/api/llm/ctr-advisor", json={"title": "Título qualquer", "niche": "n"})
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        # score é recalculado a partir das dimensões clampeadas: (10+0+8)/3*10 = 60
        assert data["score"] == 60
        assert data["clarity"] == 10  # clampeado de 15
        assert data["curiosity"] == 0  # clampeado de -1
