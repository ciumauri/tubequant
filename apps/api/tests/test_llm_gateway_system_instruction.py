"""Garante que o gateway repassa system_instruction ao HybridLLMService (isolamento por turno)."""

from unittest.mock import MagicMock, patch

import pytest


def test_llm_gateway_ask_forwards_system_instruction(db_session):
    mock_svc = MagicMock()
    mock_svc.generate_content.return_value = {
        "content": "resposta-sintética",
        "provider": "groq",
        "model": "test",
        "tokens_used": 1,
        "response_time_ms": 1,
        "cost_usd": "0",
    }
    with patch("app.api.llm.get_llm_service", return_value=mock_svc):
        from app.services.llm_gateway import LLMGateway

        gw = LLMGateway(db=db_session, user_id="00000000-0000-0000-0000-000000000001")
        out = gw.ask("Só a tarefa do usuário.", temperature=0.2, system_instruction="CONTRATO_FIXO_DE_NICHO")

    assert out == "resposta-sintética"
    mock_svc.generate_content.assert_called_once()
    kwargs = mock_svc.generate_content.call_args.kwargs
    assert kwargs["prompt"] == "Só a tarefa do usuário."
    assert kwargs["system_instruction"] == "CONTRATO_FIXO_DE_NICHO"
