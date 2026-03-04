"""
Testes unitários do use case GenerateModeledScriptUseCase.
"""
import uuid
from unittest.mock import MagicMock, patch

import pytest

from app.starter.application.use_cases.generate_modeled_script import GenerateModeledScriptUseCase


@pytest.fixture
def db():
    return MagicMock()


def _make_script_result(script: str, modeled: bool = False, hook_style=None, ref_title=None):
    return {
        "script": script,
        "metadata": {
            "niche": "n",
            "subniche": "s",
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "tokens_used": 100,
            "cost_usd": "0.001",
            "modeled": modeled,
            "reference_video_title": ref_title,
            "hook_style": hook_style,
        },
    }


@pytest.fixture
def mock_generate_script_impl():
    # O use case importa lazily de app.api.llm, então patchamos lá
    with patch("app.api.llm.generate_script_impl") as mock:
        yield mock


@pytest.fixture
def mock_parse_hook():
    with patch("app.api.llm._parse_hook_and_script") as mock:
        mock.return_value = ("Hook de teste", "Roteiro completo")
        yield mock


class TestGenerateModeledScriptUseCase:
    def test_sem_referencia_usa_modo_classico(self, db, mock_generate_script_impl, mock_parse_hook):
        mock_generate_script_impl.return_value = _make_script_result("HOOK: gancho\nROTEIRO: roteiro")
        uc = GenerateModeledScriptUseCase(db)
        result = uc.execute(user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="Tópico")
        assert result["modeled"] is False
        mock_parse_hook.assert_called_once()

    def test_com_referencia_retorna_modeled_true(self, db, mock_generate_script_impl):
        modeled_script = "[GANCHO]\nGancho virado\n[DESENVOLVIMENTO]\nDesenv\n[CONTEÚDO PRINCIPAL]\nConteúdo\n[FECHAMENTO]\nFechamento"
        mock_generate_script_impl.return_value = _make_script_result(modeled_script, modeled=True, ref_title="Ref")
        uc = GenerateModeledScriptUseCase(db)
        result = uc.execute(
            user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="T",
            reference_video_title="Ref", hook_style="negativo",
        )
        assert result["modeled"] is True
        assert result["reference_video_title"] == "Ref"
        assert result["hook_style"] == "negativo"

    def test_extrai_gancho_do_bloco_gancho(self, db, mock_generate_script_impl):
        modeled_script = "[GANCHO]\nEste é o gancho do vídeo.\n[DESENVOLVIMENTO]\nDesenv."
        mock_generate_script_impl.return_value = _make_script_result(modeled_script, modeled=True, ref_title="Ref")
        uc = GenerateModeledScriptUseCase(db)
        result = uc.execute(
            user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="T",
            reference_video_title="Ref",
        )
        assert "Este é o gancho do vídeo." in result["hook"]

    def test_fallback_hook_quando_sem_blocos(self, db, mock_generate_script_impl):
        script = "Parágrafo 1 como hook.\n\nParágrafo 2 do conteúdo."
        mock_generate_script_impl.return_value = _make_script_result(script, modeled=True, ref_title="Ref")
        uc = GenerateModeledScriptUseCase(db)
        result = uc.execute(
            user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="T",
            reference_video_title="Ref",
        )
        assert len(result["hook"]) > 0

    def test_repassa_provider_e_model_para_impl(self, db, mock_generate_script_impl, mock_parse_hook):
        mock_generate_script_impl.return_value = _make_script_result("HOOK: ok\nROTEIRO: ok")
        uc = GenerateModeledScriptUseCase(db)
        uc.execute(
            user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="T",
            provider="openai", model="gpt-4o",
        )
        call_kwargs = mock_generate_script_impl.call_args.kwargs
        assert call_kwargs["provider"] == "openai"
        assert call_kwargs["model"] == "gpt-4o"

    def test_gancho_nao_ultrapassa_400_chars(self, db, mock_generate_script_impl):
        long_text = "X" * 1000
        modeled_script = f"[GANCHO]\n{long_text}\n[DESENVOLVIMENTO]\ndesenv"
        mock_generate_script_impl.return_value = _make_script_result(modeled_script, modeled=True, ref_title="Ref")
        uc = GenerateModeledScriptUseCase(db)
        result = uc.execute(
            user_id=str(uuid.uuid4()), niche="n", subniche="s", topic="T",
            reference_video_title="Ref",
        )
        assert len(result["hook"]) <= 400
