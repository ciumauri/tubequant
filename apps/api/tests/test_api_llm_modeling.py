"""
Testes dos endpoints de modelagem de conteúdo:
  - POST /api/llm/generate-script  (uma chamada LLM)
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
    with patch("app.api.script_locale_access.resolve_and_check_script_locale", return_value="pt-BR"):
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


# ---------------------------------------------------------------------------
# generate-script (uma chamada LLM)
# ---------------------------------------------------------------------------

class TestGenerateScriptMonolithic:
    def test_generate_script_retorna_single_call(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = _script_response()
        response = client.post("/api/llm/generate-script", json={"niche": "finanças", "subniche": "investimentos"})
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["metadata"]["script_pipeline"] == "single_call"
        assert data["metadata"]["modeled"] is False
        mock_llm_service.generate_content.assert_called_once()

    def test_generate_script_reference_included_in_prompt(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = _script_response()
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
        prompt = mock_llm_service.generate_content.call_args.kwargs["prompt"]
        assert ref in prompt

    @pytest.mark.parametrize("hook_style", ["negativo", "descoberta", "contra_intuitivo", "beneficio", "pergunta"])
    def test_generate_script_aceita_estilos_de_gancho(self, client, mock_llm_service, hook_style):
        mock_llm_service.generate_content.return_value = _script_response()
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
        prompt = mock_llm_service.generate_content.call_args.kwargs["prompt"]
        assert hook_style in prompt or "GANCHO" in prompt

    def test_generate_script_longo_com_texto_sem_marcadores_dispara_completion(self):
        """Regressão: com max_words alto, Gemini às vezes devolve só o gancho em texto
        puro. O pipeline precisa normalizar para marcadores antes de validar completude,
        senão o starter cria secções vazias com `script_completion_retries=0`."""
        first = (
            "Sadiyon tak, hume yahi sikhaya gaya ki bade badshah apni taqat se raj karte "
            "the. Unki faujein, unke mahal, unka khauf. Par kya sach mein yahi tha unke "
            "raj ka sabse bada raaz?"
        )
        body = " ".join(["conteudo"] * 220)
        completed = (
            "[GANCHO]\nGancho completo.\n\n"
            f"[DESENVOLVIMENTO]\nContexto substancial com várias frases completas. {body}\n\n"
            f"[CONTEÚDO PRINCIPAL]\nConteúdo principal substancial com detalhes, exemplos e viradas. {body}\n\n"
            "[FECHAMENTO]\nFechamento completo com síntese e CTA."
        )
        service = MagicMock()
        service.generate_content.side_effect = [_script_response(first), _script_response(completed)]
        from app.api.llm import generate_script_impl

        with (
            patch("app.api.llm.get_llm_service", return_value=service),
            patch("app.api.script_locale_access.resolve_and_check_script_locale", return_value="pt-BR"),
        ):
            data = generate_script_impl(
                db=MagicMock(),
                user_id="user-1",
                niche="história",
                subniche="religião",
                topic="Tema",
                language="pt-BR",
                max_words=2000,
                reference_video_title="Allah Ne Firaun Ko Kaise Tabah Kiya?",
            )

        assert data["metadata"]["script_completion_retries"] >= 1
        assert service.generate_content.call_count >= 2
        script = data["script"]
        assert "[DESENVOLVIMENTO]\nContexto substancial" in script
        assert "[CONTEÚDO PRINCIPAL]\nConteúdo principal" in script
        assert "[FECHAMENTO]\nFechamento completo" in script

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
