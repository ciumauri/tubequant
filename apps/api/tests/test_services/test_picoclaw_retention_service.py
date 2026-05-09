"""Parse e validação do JSON de retenção PicoClaw (sem exigir binário real)."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from app.services.picoclaw_retention_service import (
    _build_picoclaw_prompt,
    _classify_picoclaw_llm_api_error,
    _extract_json_object,
    _format_transcript_for_prompt,
    _picoclaw_byok_overlay_files,
    _picoclaw_cli_model_name,
    _picoclaw_inject_byok_into_config,
    _validate_retention_payload,
    fetch_retention_beats_via_picoclaw,
)


@pytest.fixture(autouse=True)
def _mock_youtube_transcript():
    """Sem este mock, todos os testes que chamam `fetch_retention_beats_via_picoclaw`
    abortam com `picoclaw_transcript_unavailable` antes de invocar o `subprocess.run`,
    porque a função agora exige transcript real para alimentar o prompt do agente."""
    fake_segments = [
        {"start": float(i * 10), "end": float(i * 10 + 9), "text": f"frase {i}"}
        for i in range(12)
    ]
    with patch(
        "app.services.youtube_transcript_service.fetch_youtube_transcript_segments",
        return_value=fake_segments,
    ):
        yield


def _minimal_beats(n: int = 8):
    return [
        {"start": f"{i * 10}", "end": f"{i * 10 + 9}", "label": f"B{i}", "notes": f"n{i}"}
        for i in range(n)
    ]


def test_extract_json_pure():
    obj = _extract_json_object('{"beats": [], "summary": "x"}')
    assert obj == {"beats": [], "summary": "x"}


def test_extract_json_fenced():
    text = """Some preamble
```json
{"beats": [{"start": "0:00", "end": "0:09", "label": "H", "notes": "a"}]}
```
"""
    obj = _extract_json_object(text)
    assert obj is not None
    assert len(obj.get("beats", [])) == 1


def test_extract_json_embedded_in_noise():
    text = 'noise {"beats": [{"start": 0, "end": 9, "label": "x", "notes": "y"}]} tail'
    obj = _extract_json_object(text)
    assert obj is not None
    assert "beats" in obj


def test_validate_missing_beats():
    ok, reason = _validate_retention_payload({"summary": "x"})
    assert not ok
    assert reason == "missing_beats"


def test_validate_too_few_structured_beats():
    ok, reason = _validate_retention_payload(
        {
            "beats": [
                {"start": "0:00", "end": "0:05", "label": "A", "notes": "1"},
                {"start": "0:05", "end": "0:10", "label": "", "notes": ""},
            ]
        }
    )
    assert not ok
    assert reason == "beats_not_structured"


def test_validate_ok_three_plus_beats():
    beats = _minimal_beats(3)
    ok, reason = _validate_retention_payload({"beats": beats})
    assert ok
    assert reason == "ok"


def test_classify_llm_upstream_failed_generic():
    out = "Error: error processing message: LLM call failed after retries: API request failed:\n"
    r = _classify_picoclaw_llm_api_error(out)
    assert r is not None
    assert r[0] == "picoclaw_llm_upstream_failed"


def test_classify_llm_503_before_generic():
    out = "LLM call failed: API request failed:\n  Status: 503\n"
    r = _classify_picoclaw_llm_api_error(out)
    assert r is not None
    assert r[0] == "picoclaw_provider_unavailable"


def test_picoclaw_cli_model_gemini_alias():
    assert _picoclaw_cli_model_name("gemini", "gemini-2.5-flash") == "gemini-2.0-flash"
    assert _picoclaw_cli_model_name("gemini", "Gemini-2.5-Flash") == "gemini-2.0-flash"
    assert _picoclaw_cli_model_name("openai", "gpt-4o") == "gpt-4o"


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": ""}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_success(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    payload = {"video_id": "abc12345", "beats": _minimal_beats(8), "summary": "ok"}
    import json

    mock_run.return_value = MagicMock(stdout=json.dumps(payload), returncode=0)
    r = fetch_retention_beats_via_picoclaw("abc12345", locale_hint="pt-BR", timeout_sec=30)
    assert r.ok
    assert r.payload is not None
    assert len(r.payload.get("beats", [])) == 8
    mock_run.assert_called_once()
    call_kw = mock_run.call_args.kwargs
    assert "env" in call_kw
    cmd = mock_run.call_args[0][0]
    assert cmd[0]  # bin
    assert cmd[1] == "agent"
    assert cmd[2] == "--no-color"
    assert cmd[3] == "-m"


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": ""}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_no_json(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    mock_run.return_value = MagicMock(stdout="só texto sem json", returncode=0)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_no_json"


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_llm_401_auth(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    err = (
        "ERR agent pipeline_llm.go:343 > LLM call failed error=\"API request failed:\\n"
        "  Status: 401\\n  Body:   Authentication Fails (governor)\""
    )
    mock_run.return_value = MagicMock(stdout=err, returncode=1)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_provider_auth_failed"
    assert "401" in (r.message or "") or "autenticação" in (r.message or "").lower()
    # Mensagem deve incluir trecho do upstream para diagnóstico imediato.
    assert "Trecho:" in (r.message or "")
    assert "Authentication Fails" in (r.message or "")


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_llm_403_forbidden_includes_upstream_body(
    mock_settings: MagicMock, mock_run: MagicMock
):
    """403 do provider tem de chegar à API com o body real (ex.: Generative Language API
    not enabled) — sem isto o utilizador só vê uma mensagem genérica e tem de abrir os logs do container."""
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    err = (
        "ERR agent pipeline_llm.go:343 > LLM call failed error=\"API request failed:\\n"
        "  Status: 403\\n  Body: { \\\"error\\\": { \\\"code\\\": 403, "
        "\\\"message\\\": \\\"Generative Language API has not been used in project 9876\\\", "
        "\\\"status\\\": \\\"PERMISSION_DENIED\\\" } }\""
    )
    mock_run.return_value = MagicMock(stdout=err, returncode=1)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_provider_forbidden"
    msg = r.message or ""
    assert "403" in msg
    assert "Trecho:" in msg
    assert "Generative Language API" in msg
    assert "PERMISSION_DENIED" in msg


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_gateway_model_not_configured(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    err = (
        'error creating provider: model "" not found in model_list: '
        'model "" not found in model_list or providers'
    )
    mock_run.return_value = MagicMock(stdout=err, returncode=1)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_model_not_configured"
    assert "config.json" in (r.message or "")


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_docker_stopped_container(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    mock_run.return_value = MagicMock(
        stdout="OCI runtime exec failed: exec failed: cannot exec in a stopped container\n",
        returncode=1,
    )
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_container_stopped"
    assert "parado" in (r.message or "").lower()


def _base_config_with_tools() -> dict:
    """Config base mínima usada para simular o `cat /root/.picoclaw/config.json`."""
    return {
        "version": 2,
        "agents": {
            "defaults": {
                "workspace": "/root/.picoclaw/workspace",
                "model_name": "deepseek-chat",
                "max_tokens": 32768,
            }
        },
        "model_list": [
            {"model_name": "deepseek-chat", "model": "deepseek/deepseek-chat"},
        ],
        "tools": {
            "exec": {"enabled": True, "timeout_seconds": 60},
            "skills": {"enabled": True},
            "web": {"enabled": True, "provider": "auto"},
            "web_fetch": {"enabled": True},
        },
    }


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_via_docker_with_byok(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    payload = {"video_id": "abc12345", "beats": _minimal_beats(8), "summary": "ok"}
    base_cfg = _base_config_with_tools()
    # 1ª chamada: `docker exec cat config.json` — devolve o config base do container.
    # 2ª chamada: `docker exec ... picoclaw agent` — devolve o JSON dos beats.
    mock_run.side_effect = [
        MagicMock(stdout=json.dumps(base_cfg), stderr="", returncode=0),
        MagicMock(stdout=json.dumps(payload), stderr="", returncode=0),
    ]
    r = fetch_retention_beats_via_picoclaw(
        "abc12345",
        timeout_sec=30,
        byok_provider="openai",
        byok_api_key="sk-test",
        byok_model="gpt-4o",
    )
    assert r.ok
    # A segunda chamada (call_args[-1]) é a do `picoclaw agent` com o overlay.
    cmd = mock_run.call_args_list[-1][0][0]
    assert cmd[:3] == ["docker", "exec", "-i"]
    assert "OPENAI_API_KEY=sk-test" in cmd
    assert "tubequant-picoclaw-gateway" in cmd
    assert "sh" in cmd
    assert "-lc" in cmd
    config_arg = next(x for x in cmd if x.startswith("PIC_BYOK_CONFIG="))
    sec_arg = next(x for x in cmd if x.startswith("PIC_BYOK_SECURITY="))
    config_obj = json.loads(config_arg[len("PIC_BYOK_CONFIG="):])
    # Entry byok-active fica à frente, mas as outras entries herdadas continuam presentes.
    assert config_obj["model_list"][0]["model_name"] == "byok-active"
    assert config_obj["model_list"][0]["model"] == "openai/gpt-4o"
    assert any(m.get("model_name") == "deepseek-chat" for m in config_obj["model_list"])
    assert config_obj["agents"]["defaults"]["model_name"] == "byok-active"
    # Tools do config base devem estar preservadas (exec/skills, etc.) — caso contrário o
    # agent cai em "Tool not found tool=shell".
    assert config_obj["tools"]["exec"]["enabled"] is True
    assert config_obj["tools"]["skills"]["enabled"] is True
    sec_yaml = sec_arg[len("PIC_BYOK_SECURITY="):]
    assert "byok-active:0:" in sec_yaml
    assert "sk-test" in sec_yaml
    script = cmd[cmd.index("-lc") + 1]
    assert "PICOCLAW_CONFIG=" in script
    assert "picoclaw agent --no-color --model byok-active -m" in script
    assert "trap cleanup EXIT" in script


def test_picoclaw_byok_overlay_files_groq_compound_uses_openai_handler():
    """Groq Compound (id real `groq/compound`) deve usar o handler `openai/` para evitar a
    normalização agressiva do handler `groq/` (que despojaria `groq/` de mais e enviaria
    apenas `compound` ao upstream — provocando 404 'model compound does not exist')."""
    config_json, security_yaml = _picoclaw_byok_overlay_files(
        "groq", "groq/compound", "gsk_test_secret"
    )
    cfg = json.loads(config_json)
    assert cfg["model_list"][0] == {
        "model_name": "byok-active",
        "model": "openai/groq/compound",
        "api_base": "https://api.groq.com/openai/v1",
    }
    assert cfg["agents"]["defaults"]["model_name"] == "byok-active"
    assert "byok-active:0:" in security_yaml
    assert "gsk_test_secret" in security_yaml


def test_picoclaw_byok_overlay_files_groq_llama_uses_openai_handler():
    """Modelo Groq sem prefixo (`llama-3.3-70b-versatile`) também passa pelo handler openai/."""
    config_json, _ = _picoclaw_byok_overlay_files(
        "groq", "llama-3.3-70b-versatile", "gsk_test"
    )
    cfg = json.loads(config_json)
    assert cfg["model_list"][0]["model"] == "openai/llama-3.3-70b-versatile"
    assert cfg["model_list"][0]["api_base"] == "https://api.groq.com/openai/v1"


def test_picoclaw_byok_overlay_files_groq_gpt_oss_uses_openai_handler():
    """Groq também aloja modelos com `openai/` no id (ex. openai/gpt-oss-120b)."""
    config_json, _ = _picoclaw_byok_overlay_files(
        "groq", "openai/gpt-oss-120b", "gsk_test"
    )
    cfg = json.loads(config_json)
    assert cfg["model_list"][0]["model"] == "openai/openai/gpt-oss-120b"


def test_picoclaw_byok_overlay_files_gemini_no_prefix():
    """Modelo sem prefixo deve receber `<provider>/<model>` automaticamente."""
    config_json, _ = _picoclaw_byok_overlay_files(
        "gemini", "gemini-2.0-flash", "AI-test"
    )
    cfg = json.loads(config_json)
    assert cfg["model_list"][0]["model"] == "gemini/gemini-2.0-flash"
    assert (
        cfg["model_list"][0]["api_base"]
        == "https://generativelanguage.googleapis.com/v1beta"
    )


def test_picoclaw_inject_byok_into_config_preserves_tools_and_drops_existing_byok_active():
    """O overlay deve herdar tools/channels do config base e substituir qualquer entry
    `byok-active` antiga em vez de duplicar."""
    base = {
        "version": 2,
        "agents": {"defaults": {"model_name": "deepseek-chat", "max_tokens": 32768}},
        "model_list": [
            {"model_name": "byok-active", "model": "stale/old"},
            {"model_name": "deepseek-chat", "model": "deepseek/deepseek-chat"},
        ],
        "tools": {
            "exec": {"enabled": True, "timeout_seconds": 60},
            "skills": {"enabled": True},
            "web": {"enabled": True},
        },
    }
    cfg = _picoclaw_inject_byok_into_config(base, "gemini", "gemini-2.0-flash")
    assert cfg["model_list"][0] == {
        "model_name": "byok-active",
        "model": "gemini/gemini-2.0-flash",
        "api_base": "https://generativelanguage.googleapis.com/v1beta",
    }
    # Stale `byok-active` foi removida; entries normais permanecem.
    names = [m["model_name"] for m in cfg["model_list"]]
    assert names.count("byok-active") == 1
    assert "deepseek-chat" in names
    # Defaults apontam para byok-active e tools são preservadas.
    assert cfg["agents"]["defaults"]["model_name"] == "byok-active"
    assert cfg["agents"]["defaults"]["max_tokens"] == 32768
    assert cfg["tools"]["exec"]["enabled"] is True
    assert cfg["tools"]["skills"]["enabled"] is True


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_via_docker_byok_groq_compound(mock_settings: MagicMock, mock_run: MagicMock):
    """Regressão: BYOK Groq com modelo `groq/compound` deve gerar overlay correto sem precisar
    de entry pré-existente em picoclaw_data/config.json."""
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    payload = {"video_id": "abc12345", "beats": _minimal_beats(8), "summary": "ok"}
    base_cfg = _base_config_with_tools()
    mock_run.side_effect = [
        MagicMock(stdout=json.dumps(base_cfg), stderr="", returncode=0),
        MagicMock(stdout=json.dumps(payload), stderr="", returncode=0),
    ]
    r = fetch_retention_beats_via_picoclaw(
        "abc12345",
        timeout_sec=30,
        byok_provider="groq",
        byok_api_key="gsk_test",
        byok_model="groq/compound",
    )
    assert r.ok
    cmd = mock_run.call_args_list[-1][0][0]
    assert "GROQ_API_KEY=gsk_test" in cmd
    config_arg = next(x for x in cmd if x.startswith("PIC_BYOK_CONFIG="))
    config_obj = json.loads(config_arg[len("PIC_BYOK_CONFIG="):])
    # Para Groq usamos handler openai/ + api_base groq, evitando a normalização agressiva
    # do handler nativo `groq/` (que envia só `compound` ao upstream e dá 404).
    assert config_obj["model_list"][0]["model"] == "openai/groq/compound"
    assert config_obj["model_list"][0]["api_base"] == "https://api.groq.com/openai/v1"
    # Tools herdadas do base.
    assert config_obj["tools"]["exec"]["enabled"] is True


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_via_docker_exec(mock_settings: MagicMock, mock_run: MagicMock):
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    payload = {"video_id": "abc12345", "beats": _minimal_beats(8), "summary": "ok"}
    mock_run.return_value = MagicMock(stdout=json.dumps(payload), returncode=0)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert r.ok
    cmd = mock_run.call_args[0][0]
    assert cmd[:5] == ["docker", "exec", "-i", "tubequant-picoclaw-gateway", "picoclaw"]
    assert cmd[5] == "agent"
    assert cmd[6] == "--no-color"
    assert cmd[7] == "-m"


def test_format_transcript_truncates_safely():
    """Transcript longo deve ser truncado a `_TRANSCRIPT_MAX_CHARS` e marcado para o LLM."""
    huge = [
        {"start": float(i), "end": float(i + 1), "text": "x" * 200}
        for i in range(500)
    ]
    text = _format_transcript_for_prompt(huge)
    assert len(text) <= 14000 + 50
    assert "transcript truncado" in text


def test_build_prompt_with_transcript_forces_language_and_no_tools():
    transcript = "0:00-0:09 hello world\n0:10-0:19 something else"
    prompt = _build_picoclaw_prompt(
        "abc12345", locale_hint="pt-BR", transcript_text=transcript
    )
    # Deve incluir o transcript fornecido
    assert "TRANSCRIPT" in prompt
    assert "hello world" in prompt
    # Deve forçar idioma e proibir uso de ferramentas externas
    assert "pt-BR" in prompt
    assert "Não use ferramentas externas" in prompt
    # Não deve voltar a pedir ao agente para abrir o vídeo (porque ele não consegue)
    assert "abrir o vídeo" not in prompt.lower()


def test_build_prompt_without_transcript_returns_empty_beats_instruction():
    prompt = _build_picoclaw_prompt("abc12345", locale_hint="pt-BR", transcript_text="")
    assert "transcript_unavailable" in prompt or "beats: []" in prompt


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
@patch(
    "app.services.youtube_transcript_service.fetch_youtube_transcript_segments",
    return_value=None,
)
def test_fetch_aborts_when_transcript_unavailable(
    _mock_transcript: MagicMock,
    mock_settings: MagicMock,
    mock_run: MagicMock,
):
    """Sem transcript, o serviço aborta cedo com `picoclaw_transcript_unavailable` e
    NUNCA invoca o agente — porque o PicoClaw stock não consegue analisar vídeo nativamente."""
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert not r.ok
    assert r.reason == "picoclaw_transcript_unavailable"
    mock_run.assert_not_called()


@patch.dict("os.environ", {"PICOCLAW_DOCKER_CONTAINER": "tubequant-picoclaw-gateway"}, clear=False)
@patch("app.services.picoclaw_retention_service.subprocess.run")
@patch("app.services.picoclaw_retention_service.settings")
def test_fetch_injects_transcript_into_prompt(
    mock_settings: MagicMock, mock_run: MagicMock
):
    """O transcript devolvido pelo `youtube_transcript_service` (mockado pelo autouse
    fixture) deve aparecer no prompt enviado ao agente — caso contrário, o LLM alucina."""
    mock_settings.picoclaw_docker_container = ""
    mock_settings.picoclaw_docker_bin = "docker"
    mock_settings.picoclaw_bin = "picoclaw"
    mock_settings.picoclaw_config_path = ""
    payload = {"video_id": "abc12345", "beats": _minimal_beats(8), "summary": "ok"}
    mock_run.return_value = MagicMock(stdout=json.dumps(payload), returncode=0)
    r = fetch_retention_beats_via_picoclaw("abc12345", timeout_sec=30)
    assert r.ok
    cmd = mock_run.call_args[0][0]
    prompt = cmd[cmd.index("-m") + 1]
    assert "TRANSCRIPT" in prompt
    assert "frase 0" in prompt
