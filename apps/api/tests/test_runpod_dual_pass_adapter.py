"""Testes do adapter RunPod Qwen + Granite (mocks HTTP)."""
from __future__ import annotations

from unittest.mock import patch

from app.llm.application.niche_dna_service import (
    extract_niche_descriptor_from_system_instruction,
    resolve_niche_dna,
)
from app.llm.infrastructure.runpod_dual_pass_adapter import RunPodDualPassScriptAdapter
from app.llm.infrastructure.runpod_job_client import (
    RunPodServerlessJobClient,
    coerce_runpod_full_job_response,
    coerce_runpod_output_text,
)


def test_extract_niche_from_en_lock():
    sys_ix = (
        "NICHE LOCK (MANDATORY): Every example MUST fit ONLY: Finanças pessoais e renda fixa. "
        "FORBIDDEN aviation."
    )
    assert "Finanças pessoais" in extract_niche_descriptor_from_system_instruction(sys_ix)


def test_coerce_runpod_output_openai_style():
    out = {"choices": [{"message": {"content": "Connection successful!"}}]}
    assert coerce_runpod_output_text(out) == "Connection successful!"


def test_coerce_runpod_full_job_response_root_text():
    raw = {"status": "COMPLETED", "delayTime": 1, "text": "  ok  "}
    assert coerce_runpod_full_job_response(raw) == "ok"


def test_coerce_runpod_vllm_choices_tokens():
    """Hub vLLM: texto em choices[0].tokens (lista de strings), não message.content."""
    out = {
        "choices": [
            {
                "tokens": ["IDEIA", " 1:", "\n", "TITULO:", " ", "Test", "\n"],
            }
        ]
    }
    assert "IDEIA" in coerce_runpod_output_text(out)
    assert "TITULO:" in coerce_runpod_output_text(out)
    assert "Test" in coerce_runpod_output_text(out)
    # Não deve cair no repr de dict
    assert not coerce_runpod_output_text(out).strip().startswith("{")


def test_resolve_niche_dna_explicit_key():
    dna = resolve_niche_dna(system_instruction=None, explicit_key="TECH_OUTLIER")
    assert dna.key == "TECH_OUTLIER"
    assert "Tecnologia" in dna.name


@patch.object(RunPodServerlessJobClient, "execute", autospec=True)
def test_dual_pass_calls_qwen_then_granite(mock_execute):
    def _side_effect(self, endpoint_id, input_payload, **kwargs):
        if endpoint_id == "qwen-test":
            assert "sampling_params" in input_payload
            assert input_payload["sampling_params"]["seed"] > 0
            assert "STRICT MODE" in input_payload["prompt"]
            return {"status": "COMPLETED", "output": {"text": "Raw mentions cockpit noise"}}
        if endpoint_id == "granite-test":
            assert "messages" in input_payload
            return {"status": "COMPLETED", "output": {"text": "Raw mentions cockpit noise"}}
        raise AssertionError(f"unexpected endpoint {endpoint_id}")

    mock_execute.side_effect = _side_effect

    adapter = RunPodDualPassScriptAdapter(
        api_key="k",
        serverless_base_url="https://api.runpod.ai/v2",
        qwen_endpoint_id="qwen-test",
        granite_endpoint_id="granite-test",
        dual_pass=True,
        use_runsync=True,
        runsync_wait_ms=120000,
        http_timeout_seconds=120.0,
        qwen_top_p=0.85,
        qwen_top_k=-1,
        granite_temperature=0.1,
        granite_top_p=0.9,
        poll_interval_seconds=1.0,
        poll_timeout_seconds=60.0,
        max_regenerate_on_contamination=0,
    )
    text, meta = adapter.complete(
        user_prompt="Write section.",
        system_instruction="NICHE LOCK: MUST fit ONLY: Finanças.",
        niche_descriptor="",
        explicit_dna_key="FINANCAS_ESTOICO",
        max_tokens=512,
        qwen_temperature=0.35,
    )
    assert "cockpit" in text
    assert mock_execute.call_count == 2
    assert meta.get("runpod_sanitized") is True


@patch.object(RunPodServerlessJobClient, "execute", autospec=True)
def test_single_pass_when_dual_off(mock_execute):
    mock_execute.return_value = {"status": "COMPLETED", "output": {"text": "Only qwen"}}

    adapter = RunPodDualPassScriptAdapter(
        api_key="k",
        serverless_base_url="https://api.runpod.ai/v2",
        qwen_endpoint_id="qwen-test",
        granite_endpoint_id="granite-test",
        dual_pass=False,
        use_runsync=True,
        runsync_wait_ms=120000,
        http_timeout_seconds=120.0,
        qwen_top_p=0.85,
        qwen_top_k=-1,
        granite_temperature=0.1,
        granite_top_p=0.9,
        poll_interval_seconds=1.0,
        poll_timeout_seconds=60.0,
    )
    text, meta = adapter.complete(
        user_prompt="Hi",
        system_instruction=None,
        niche_descriptor="Geral",
        explicit_dna_key=None,
        max_tokens=100,
        qwen_temperature=0.4,
    )
    assert text == "Only qwen"
    assert mock_execute.call_count == 1
    assert meta.get("runpod_sanitized") is False
