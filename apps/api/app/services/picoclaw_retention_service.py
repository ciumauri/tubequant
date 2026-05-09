from __future__ import annotations

import json
import logging
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PicoClawRetentionResult:
    ok: bool
    payload: Optional[dict[str, Any]] = None
    reason: str = "unknown"
    message: str = ""


_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
# Saída colorida do PicoClaw CLI (banner + logs)
_ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE_RE.sub("", text or "")


def _extract_json_object(text: str) -> Optional[dict[str, Any]]:
    """
    Extrai o primeiro objeto JSON do output do PicoClaw.
    Aceita:
    - JSON puro
    - fenced ```json ... ```
    """
    raw = (text or "").strip()
    if not raw:
        return None
    m = _JSON_FENCE_RE.search(raw)
    if m:
        raw = (m.group(1) or "").strip()
    # Tentar parse direto
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    # Fallback: achar primeiro {...} balanceado (heurístico simples)
    start = raw.find("{")
    end = raw.rfind("}")
    if start >= 0 and end > start:
        try:
            obj = json.loads(raw[start : end + 1])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


def _classify_docker_exec_error(output: str) -> tuple[str, str] | None:
    """
    Mensagens típicas do `docker exec` quando o gateway PicoClaw não está disponível.
    Devolve (reason, message_pt) ou None se não for um caso conhecido.
    """
    o = (output or "").lower()
    if "cannot exec in a stopped container" in o or "is not running" in o:
        return (
            "picoclaw_container_stopped",
            "O container PicoClaw está parado. Suba o gateway antes de gerar o roteiro: "
            "docker compose -f docker-compose.yml -f docker-compose.picoclaw.yml --profile picoclaw up -d picoclaw-gateway",
        )
    if "no such container" in o:
        return (
            "picoclaw_container_missing",
            "Não existe container com o nome configurado em PICOCLAW_DOCKER_CONTAINER. "
            "Confirme o compose e o container_name (ex.: tubequant-picoclaw-gateway).",
        )
    return None


def _classify_picoclaw_gateway_config_error(output: str) -> tuple[str, str] | None:
    """
    Erros do gateway PicoClaw (config inválida) que aparecem no output do CLI/agent.
    Ex.: modelo por defeito vazio em ~/.picoclaw/config.json → crash loop do container.
    """
    o = output or ""
    if "not found in model_list" not in o:
        return None
    # Go imprime model "" quando o nome do modelo está vazio no config.
    if 'model ""' in o or re.search(r'model\s+""\s+not found', o):
        return (
            "picoclaw_model_not_configured",
            "O PicoClaw está com o modelo por defeito vazio ou inexistente em model_list. "
            "Edite picoclaw_data/config.json (volume mapeado para /root/.picoclaw), escolha um modelo "
            "que exista na lista/configuração de providers, guarde e reinicie o serviço picoclaw-gateway. "
            "Documentação: https://docs.picoclaw.io/docs/docker/",
        )
    mq = re.search(r'model\s+"([^"]*)"\s+not found in model_list', _strip_ansi(o))
    if mq:
        mid = (mq.group(1) or "").strip()
        return (
            "picoclaw_model_not_in_gateway",
            f'O modelo «{mid}» não está em model_list no picoclaw_data/config.json do gateway. '
            "O `picoclaw agent --model` tem de coincidir com o campo model_name de uma entrada nessa lista "
            "(ou alinha o nome do modelo na config BYOK com uma entrada que já exista no PicoClaw).",
        )
    return None


def _extract_llm_failure_detail(raw: str, limit: int = 1400) -> str:
    """Extrai bloco a partir de Error: / LLM call failed para mostrar Status/Body ao utilizador."""
    s = _strip_ansi(raw or "").strip()
    if not s:
        return ""
    lower = s.lower()
    start = s.find("Error:")
    if start < 0:
        start = lower.find("llm call failed")
    if start < 0:
        start = lower.find("api request failed")
    if start < 0:
        return s[:limit] + ("…" if len(s) > limit else "")
    chunk = s[start : start + limit].strip()
    return chunk + ("…" if len(s) - start > limit else "")


def _with_upstream_detail(base: str, raw: str) -> str:
    """Anexa o trecho do output do CLI (Status/Body do provider) à mensagem PT, se existir."""
    detail = _extract_llm_failure_detail(raw)
    if detail and detail not in base:
        return f"{base} Trecho: {detail}"
    return base


def _classify_picoclaw_llm_api_error(output: str) -> tuple[str, str] | None:
    """
    Falhas na chamada HTTP ao LLM dentro do agente PicoClaw (keys / quotas).
    Devolve sempre o trecho do upstream (Status/Body) anexado à mensagem PT
    para o utilizador conseguir diagnosticar sem ter de abrir os logs do container.
    """
    o = _strip_ansi(output or "")
    ol = o.lower()
    if "status: 401" in ol or "status code: 401" in ol:
        if "authentication" in ol or "unauthorized" in ol or "governor" in ol:
            base = (
                "O PicoClaw rejeitou a autenticação no provider LLM (HTTP 401). "
                "Confirma a API key do modelo configurado em picoclaw_data (ex.: "
                "variáveis do provider no container ou ficheiros de secrets do PicoClaw) e reinicia o gateway."
            )
        else:
            base = (
                "O provider LLM do PicoClaw devolveu 401. "
                "Verifica credenciais e o modelo escolhido em picoclaw_data/config.json."
            )
        return ("picoclaw_provider_auth_failed", _with_upstream_detail(base, output))
    if "status: 429" in ol or "rate limit" in ol:
        base = "O provider LLM limitou pedidos (429 / rate limit). Tenta mais tarde ou outro modelo."
        return ("picoclaw_provider_rate_limited", _with_upstream_detail(base, output))
    if "status: 402" in ol or "payment required" in ol or "insufficient quota" in ol:
        base = "Quota ou faturação no provider LLM (HTTP 402 / quota). Verifica saldo e limites na consola do provedor."
        return ("picoclaw_provider_quota", _with_upstream_detail(base, output))
    if "status: 403" in ol or "status code: 403" in ol or "permission denied" in ol:
        base = "O provider recusou o pedido (403). Verifica se a chave tem acesso ao modelo e à API escolhidos."
        return ("picoclaw_provider_forbidden", _with_upstream_detail(base, output))
    if "status: 404" in ol or "status code: 404" in ol:
        base = "Recurso ou modelo não encontrado no upstream (404). Confirma o id do modelo no provider."
        return ("picoclaw_provider_not_found", _with_upstream_detail(base, output))
    if "status: 400" in ol or "status code: 400" in ol or "invalid request" in ol:
        base = "Pedido inválido para o LLM (400). Modelo ou parâmetros podem ser incompatíveis com o provider."
        return ("picoclaw_provider_bad_request", _with_upstream_detail(base, output))
    if "status: 503" in ol or "status: 502" in ol or "overloaded" in ol or "unavailable" in ol:
        base = "Serviço do LLM indisponível ou sobrecarregado (502/503). Tenta mais tarde."
        return ("picoclaw_provider_unavailable", _with_upstream_detail(base, output))
    if (
        "llm call failed" in ol
        or "api request failed" in ol
        or "error processing message" in ol
    ):
        base = (
            "O PicoClaw não concluiu a chamada ao LLM (retries esgotados ou erro de rede/upstream). "
            "Confirma quota, modelo ativo na Google/OpenAI/etc., e que a chave BYOK corresponde ao provider."
        )
        return ("picoclaw_llm_upstream_failed", _with_upstream_detail(base, output))
    return None


def _short_cli_message(raw: str, limit: int = 800) -> str:
    """Remove ANSI e corta para JSON de erro HTTP legível."""
    s = _strip_ansi(raw or "").strip()
    if not s:
        return ""
    # Preferir linha útil (sem banner ASCII)
    for line in s.splitlines():
        x = line.strip()
        if x.startswith("Error:") or x.startswith("error creating provider"):
            return (x[:limit] + ("…" if len(x) > limit else ""))
    for line in s.splitlines():
        if "LLM call failed" in line or "API request failed" in line:
            chunk = line.strip()
            return (chunk[:limit] + ("…" if len(chunk) > limit else ""))
    return s[:limit] + ("…" if len(s) > limit else "")


def _validate_retention_payload(obj: dict[str, Any]) -> tuple[bool, str]:
    """
    Regras duras: precisa de beats com tempos exatos.
    Esperado (mínimo):
      { "beats": [ { "start": "0:00" | 0, "end": "0:09" | 9, "label": str, ... }, ... ] }
    """
    beats = obj.get("beats")
    if not isinstance(beats, list) or not beats:
        return False, "missing_beats"
    good = 0
    for b in beats[:200]:
        if not isinstance(b, dict):
            continue
        if "start" not in b or "end" not in b:
            continue
        if not (b.get("label") or b.get("notes") or b.get("summary")):
            continue
        good += 1
    if good < 3:
        return False, "beats_not_structured"
    return True, "ok"


# Provedores BYOK do TubeQuant que o PicoClaw costuma mapear via env (model_list no container).
_PIC_BYOK_PROVIDERS: frozenset[str] = frozenset({"openai", "gemini", "groq", "anthropic"})


def _picoclaw_cli_model_name(provider_id: str, byok_model_name: str) -> str:
    """
    `picoclaw agent --model` tem de corresponder a um `model_name` em config.json → model_list.
    O catálogo BYOK do TubeQuant usa IDs mais novos que o template stock do PicoClaw — aqui
    mapeamos para nomes normalmente presentes em picoclaw_data/config.json oficial.
    """
    p = (provider_id or "").strip().lower()
    m = (byok_model_name or "").strip()
    if not m:
        return m
    lo = m.lower()
    aliases: dict[tuple[str, str], str] = {
        ("gemini", "gemini-2.5-flash"): "gemini-2.0-flash",
        ("gemini", "gemini-2.5-pro"): "gemini-2.0-flash",
        ("gemini", "gemini-2.5-flash-preview"): "gemini-2.0-flash",
        ("gemini", "gemini-3-flash-preview"): "gemini-flash",
        ("gemini", "gemini-3-pro-preview"): "gemini-flash",
    }
    return aliases.get((p, lo), m)


def _picoclaw_env_for_provider(provider_id: str, api_key: str) -> dict[str, str]:
    """Variáveis de ambiente que o PicoClaw espera por provider (convenção OpenAI-compatible)."""
    p = (provider_id or "").strip().lower()
    key = (api_key or "").strip()
    if not key:
        return {}
    if p == "openai":
        return {"OPENAI_API_KEY": key}
    if p == "anthropic":
        return {"ANTHROPIC_API_KEY": key}
    if p == "gemini":
        # PicoClaw / Google GenAI: vários binários aceitam um dos dois.
        return {"GEMINI_API_KEY": key, "GOOGLE_API_KEY": key}
    if p == "groq":
        return {"GROQ_API_KEY": key}
    return {}


_BYOK_OVERLAY_MODEL_NAME = "byok-active"

# Endpoint padrão por provider BYOK (PicoClaw resolve via prefixo, mas damos para garantir).
_BYOK_PROVIDER_API_BASE: dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "groq": "https://api.groq.com/openai/v1",
}


def _byok_entry_for(provider_id: str, model: str) -> dict[str, Any]:
    """
    Constrói a entry `byok-active` para o `model_list` do overlay.

    Para Groq usamos o handler OpenAI-compatível (`openai/<id>` + `api_base` Groq) porque o
    handler nativo `groq/` reescreve ids contendo `groq/` (ex.: `groq/groq/compound` chega
    ao upstream como `compound` em vez de `groq/compound`, e a Groq devolve 404). O handler
    `openai/` apenas remove o primeiro segmento, preservando o id real do modelo.
    """
    p = (provider_id or "").strip().lower()
    raw_model = (model or "").strip()
    protocol_prefix = "openai" if p == "groq" else p
    model_with_prefix = (
        f"{protocol_prefix}/{raw_model}" if protocol_prefix else raw_model
    )
    api_base = _BYOK_PROVIDER_API_BASE.get(p, "")

    entry: dict[str, Any] = {
        "model_name": _BYOK_OVERLAY_MODEL_NAME,
        "model": model_with_prefix,
    }
    if api_base:
        entry["api_base"] = api_base
    return entry


def _picoclaw_inject_byok_into_config(
    base_config: dict[str, Any], provider_id: str, model: str
) -> dict[str, Any]:
    """
    Recebe o `config.json` real do PicoClaw (lido do container) e devolve uma cópia em
    que o `model_list` tem a entry `byok-active` à frente, e `agents.defaults.model_name`
    aponta para `byok-active`. Mantém TODAS as outras secções (tools, channels, etc.) para
    o agent ter acesso às mesmas ferramentas que o gateway interativo (exec/skills/web/…).
    """
    cfg = json.loads(json.dumps(base_config))
    entry = _byok_entry_for(provider_id, model)

    model_list = cfg.get("model_list")
    if not isinstance(model_list, list):
        model_list = []
    model_list = [m for m in model_list if (
        isinstance(m, dict) and m.get("model_name") != _BYOK_OVERLAY_MODEL_NAME
    )]
    cfg["model_list"] = [entry, *model_list]

    agents = cfg.get("agents") if isinstance(cfg.get("agents"), dict) else {}
    defaults = agents.get("defaults") if isinstance(agents.get("defaults"), dict) else {}
    defaults["model_name"] = _BYOK_OVERLAY_MODEL_NAME
    agents["defaults"] = defaults
    cfg["agents"] = agents

    return cfg


def _picoclaw_byok_overlay_files(
    provider_id: str,
    model: str,
    api_key: str,
    *,
    base_config: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """
    Devolve (config_json, security_yaml) para um overlay em pasta tmp dentro do container.

    Quando `base_config` é fornecido (caminho normal em produção), o overlay herda toda a
    configuração real do PicoClaw (tools, channels, prompts) e apenas substitui a entry
    `byok-active` no `model_list` e `agents.defaults.model_name`. Sem `base_config` é usado
    um config minimal — útil só para testes unitários.
    """
    if base_config is not None:
        cfg = _picoclaw_inject_byok_into_config(base_config, provider_id, model)
    else:
        entry = _byok_entry_for(provider_id, model)
        cfg = {
            "version": 2,
            "agents": {
                "defaults": {
                    "workspace": "/root/.picoclaw/workspace",
                    "restrict_to_workspace": False,
                    "allow_read_outside_workspace": True,
                    "model_name": _BYOK_OVERLAY_MODEL_NAME,
                    "max_tokens": 32768,
                    "max_tool_iterations": 50,
                    "summarize_message_threshold": 20,
                    "summarize_token_percent": 75,
                }
            },
            "model_list": [entry],
            "tools": {
                "web": {"enabled": True, "provider": "auto", "fetch_limit_bytes": 10485760, "format": "plaintext"},
                "web_fetch": {"enabled": True},
                "exec": {"enabled": True, "timeout_seconds": 60},
                "skills": {"enabled": True},
                "message": {"enabled": True},
                "spawn": {"enabled": True},
                "subagent": {"enabled": True},
                "read_file": {"enabled": True},
                "list_dir": {"enabled": True},
                "find_skills": {"enabled": True},
                "mcp": {"enabled": False},
            },
        }

    config_json = json.dumps(cfg, ensure_ascii=False, indent=2)
    key_escaped = (api_key or "").replace("'", "''")
    security_yaml = (
        "model_list:\n"
        f"  {_BYOK_OVERLAY_MODEL_NAME}:0:\n"
        "    api_keys:\n"
        f"      - '{key_escaped}'\n"
        f"  {_BYOK_OVERLAY_MODEL_NAME}:\n"
        "    api_keys:\n"
        f"      - '{key_escaped}'\n"
    )
    return config_json, security_yaml


def _read_picoclaw_base_config(docker_bin: str, container: str) -> dict[str, Any] | None:
    """Lê o `/root/.picoclaw/config.json` do container PicoClaw via `docker exec cat`.

    Devolve `None` se o ficheiro não puder ser lido ou parseado — caller cai no overlay
    minimal (mantém comportamento anterior em situações degradadas).
    """
    try:
        p = subprocess.run(
            [docker_bin, "exec", "-i", container, "cat", "/root/.picoclaw/config.json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
    except Exception as exc:
        logger.warning("PicoClaw: falha a ler config base do container (%s): %s", container, exc)
        return None
    if p.returncode != 0:
        logger.warning(
            "PicoClaw: docker exec cat config.json saiu com %s: %s",
            p.returncode,
            (p.stderr or "")[:200],
        )
        return None
    try:
        obj = json.loads(p.stdout or "")
        if isinstance(obj, dict):
            return obj
    except Exception as exc:
        logger.warning("PicoClaw: config base não é JSON válido: %s", exc)
    return None


_PICOCLAW_DOCKER_BYOK_OVERLAY_SCRIPT = r"""
set -eu
prompt="$1"
dir="$(mktemp -d /tmp/picoclaw-byok.XXXXXX)"
cleanup() {
  rm -rf "$dir"
}
trap cleanup EXIT HUP INT TERM

printf '%s' "$PIC_BYOK_CONFIG" > "$dir/config.json"
printf '%s' "$PIC_BYOK_SECURITY" > "$dir/.security.yml"
chmod 600 "$dir/.security.yml"

PICOCLAW_CONFIG="$dir/config.json" picoclaw agent --no-color --model byok-active -m "$prompt"
"""


def resolve_retention_byok(
    db: Session,
    user_id: str,
    *,
    preferred_llm_config_id: str | None,
) -> tuple[str, str, str] | None:
    """
    Resolve (provider_id, api_key, model_name) para o PicoClaw usar o mesmo BYOK que o roteiro.
    Provedores Picoclaw-compatíveis: openai, gemini, groq, anthropic (RunPod excluído).
    """
    from app.models.llm_config import UserLLMConfig
    from app.services.hybrid_llm_service import (
        HybridLLMService,
        LLMProvider,
        reorder_byok_queue_for_request_type,
    )

    uid = str(user_id).strip()
    if not uid:
        return None

    enc_key = settings.encryption_key or "default-encryption-key-change-in-production"
    svc = HybridLLMService(db, enc_key)

    def _row_ok(row: UserLLMConfig | None) -> bool:
        if not row or not svc._config_is_enabled(row):
            return False
        if row.provider_id == LLMProvider.RUNPOD.value:
            return False
        if row.provider_id not in _PIC_BYOK_PROVIDERS:
            return False
        return True

    if preferred_llm_config_id:
        pref = str(preferred_llm_config_id).strip()
        try:
            row = (
                db.query(UserLLMConfig)
                .filter(
                    UserLLMConfig.id == pref,
                    UserLLMConfig.user_id == uid,
                    UserLLMConfig.is_active == True,
                )
                .first()
            )
            if _row_ok(row):
                api_key = svc.get_user_api_key(uid, pref)
                if (api_key or "").strip():
                    return (row.provider_id, api_key.strip(), (row.model_name or "").strip())
        except Exception as exc:
            logger.warning("PicoClaw BYOK: preferred config %s unusable: %s", pref, exc)

    queue = svc._get_ordered_full_configs_for_generation(uid)
    queue = reorder_byok_queue_for_request_type("script_generation", queue)
    for c in queue:
        prov = (c.get("provider") or "").strip().lower()
        if prov not in _PIC_BYOK_PROVIDERS:
            continue
        api_key = (c.get("api_key") or "").strip()
        model = (c.get("model") or "").strip()
        if api_key and model:
            return (prov, api_key, model)
    return None


_TRANSCRIPT_MAX_SEGMENTS = 240
_TRANSCRIPT_MAX_CHARS = 14000


def _format_transcript_for_prompt(segments: list[dict[str, Any]] | None) -> str:
    """Formata segmentos do transcript em texto curto e legível para incluir no prompt.

    Cada linha: `mm:ss-mm:ss text`. Trunca para `_TRANSCRIPT_MAX_SEGMENTS`/`_TRANSCRIPT_MAX_CHARS`
    para não rebentar a context window de modelos pequenos (Gemini Flash, Groq Compound).
    """
    if not segments:
        return ""

    def _mmss(s: float) -> str:
        s = max(0, int(s))
        return f"{s // 60}:{s % 60:02d}"

    lines: list[str] = []
    total = 0
    for seg in segments[:_TRANSCRIPT_MAX_SEGMENTS]:
        try:
            start = float(seg.get("start", 0))
            end = float(seg.get("end", start))
            text = (seg.get("text") or "").strip()
        except (TypeError, ValueError):
            continue
        if not text:
            continue
        line = f"{_mmss(start)}-{_mmss(end)} {text}"
        if total + len(line) + 1 > _TRANSCRIPT_MAX_CHARS:
            lines.append("[... transcript truncado ...]")
            break
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)


def _build_picoclaw_prompt(
    video_id: str,
    *,
    locale_hint: str | None = None,
    transcript_text: str = "",
) -> str:
    """Prompt de integração: exige JSON estrito; quando há transcript, força raciocínio
    apenas sobre o texto fornecido (o PicoClaw não consegue analisar vídeo nativamente)."""
    vid = (video_id or "").strip()
    lang = (locale_hint or "").strip() or "pt-BR"

    has_transcript = bool(transcript_text.strip())
    transcript_block = (
        f"\nTRANSCRIPT (legendas oficiais com timestamps; o idioma original pode ser "
        f"qualquer um — traduz mentalmente para {lang} antes de gerar os beats):\n"
        f"{transcript_text}\n"
        if has_transcript
        else ""
    )
    instructions = (
        "Use os timestamps do TRANSCRIPT acima para definir start/end de cada beat. "
        "Não inventes tempos: arredonda apenas para o segundo mais próximo dos próprios "
        "timestamps. Se o transcript estiver noutro idioma, traduz o conteúdo dos labels "
        f"e notes para {lang} (mantém os tempos). Se o transcript estiver vazio ou "
        "incompleto, devolve JSON com `beats: []`."
        if has_transcript
        else "Sem transcript disponível, devolve JSON com `beats: []` e `summary: \"transcript_unavailable\"`."
    )

    return f"""
Você é um analista de retenção de vídeo. Recebe o transcript com timestamps e devolve um
JSON estruturado de beats. **Não use ferramentas externas, apenas o transcript abaixo.**

Vídeo: https://www.youtube.com/watch?v={vid}
{transcript_block}
INSTRUÇÕES:
- {instructions}
- Idioma OBRIGATÓRIO em todas as strings de saída: {lang}. NÃO uses outro idioma.
- Resposta DEVE ser um único JSON válido, sem markdown, sem comentários, sem texto antes ou
  depois. Nada de blocos de código.
- O JSON DEVE conter a chave "beats" com uma lista de >= 8 itens (a menos que o transcript
  esteja vazio — nesse caso "beats: []").
- Cada beat: {{ "start": "mm:ss", "end": "mm:ss", "label": str, "notes": str }} — label e
  notes curtos, objetivos, em {lang}.

FORMATO EXEMPLO (JSON puro, nada antes ou depois):
{{
  "video_id": "{vid}",
  "beats": [
    {{"start": "0:00", "end": "0:09", "label": "Hook", "notes": "..."}}
  ],
  "summary": "..."
}}
""".strip()


def fetch_retention_beats_via_picoclaw(
    video_id: str,
    *,
    locale_hint: str | None = None,
    timeout_sec: int = 180,
    byok_provider: str | None = None,
    byok_api_key: str | None = None,
    byok_model: str | None = None,
) -> PicoClawRetentionResult:
    """
    Integração 'bare metal': invoca o binário `picoclaw` localmente (agente real),
    e exige JSON estruturado. Sem JSON → falha (sem fallback genérico).

    Com BYOK (docker exec): injeta API key no processo via `docker exec -e` e `--model`
    para alinhar ao model_list do PicoClaw (evita usar só a chave do volume em picoclaw_data).
    """
    vid = (video_id or "").strip()
    if not vid or len(vid) < 6:
        return PicoClawRetentionResult(False, None, "invalid_video_id", "video_id inválido.")

    picoclaw_bin = (getattr(settings, "picoclaw_bin", None) or os.getenv("PICOCLAW_BIN") or "picoclaw").strip()
    picoclaw_config = (getattr(settings, "picoclaw_config_path", None) or os.getenv("PICOCLAW_CONFIG") or "").strip()
    docker_container = (getattr(settings, "picoclaw_docker_container", None) or os.getenv("PICOCLAW_DOCKER_CONTAINER") or "").strip()
    docker_bin = (getattr(settings, "picoclaw_docker_bin", None) or os.getenv("PICOCLAW_DOCKER_BIN") or "docker").strip()

    # PicoClaw não consegue analisar vídeos nativamente (sem ferramenta de transcrição).
    # Buscamos o transcript do YouTube e injetamos no prompt — o agente fica responsável
    # apenas por agrupar transcript -> beats.
    transcript_text = ""
    try:
        from app.services.youtube_transcript_service import (
            fetch_youtube_transcript_segments,
        )
        segments = fetch_youtube_transcript_segments(vid)
        transcript_text = _format_transcript_for_prompt(segments)
        logger.warning(
            "PicoClaw retention transcript: video_id=%s segments=%d chars=%d",
            vid,
            len(segments) if segments else 0,
            len(transcript_text),
        )
    except Exception as exc:
        logger.warning("PicoClaw retention: falha a obter transcript de %s: %s", vid, exc)

    if not transcript_text:
        return PicoClawRetentionResult(
            False,
            None,
            "picoclaw_transcript_unavailable",
            "Não foi possível obter legendas do YouTube para este vídeo (sem captions, "
            "vídeo privado, geo-bloqueio ou IP bloqueado pelo YouTube). O PicoClaw não "
            "consegue extrair beats sem transcript.",
        )

    prompt = _build_picoclaw_prompt(
        vid, locale_hint=locale_hint, transcript_text=transcript_text
    )
    env = dict(os.environ)
    if picoclaw_config:
        env["PICOCLAW_CONFIG"] = picoclaw_config

    prov = (byok_provider or "").strip().lower()
    key = (byok_api_key or "").strip()
    model = (byok_model or "").strip()
    inject_byok = bool(key and prov and model)
    env_vars: dict[str, str] = {}
    if inject_byok:
        env_vars = _picoclaw_env_for_provider(prov, key)
        if not env_vars:
            return PicoClawRetentionResult(
                False,
                None,
                "picoclaw_byok_provider_unsupported",
                f"O provedor BYOK «{prov}» não é suportado pelo PicoClaw neste fluxo. "
                "Use OpenAI, Anthropic, Google Gemini ou Groq nas Configurações de LLM, ou use uma dessas chaves na fila.",
            )
        # Com docker exec, as keys vão só via `-e` para dentro do container (não poluir env da API).
        if not docker_container:
            env.update(env_vars)

    if docker_container:
        # Config e workspace vêm do volume montado em ~/.picoclaw dentro do container (Compose).
        # Não passar PICOCLAW_CONFIG do host — caminhos locais quebram dentro do container.
        cmd: list[str] = [docker_bin, "exec", "-i"]
        if inject_byok:
            # Overlay temporário (config.json + .security.yml) numa pasta tmp dentro do container,
            # apontado por PICOCLAW_CONFIG. Permite usar QUALQUER modelo BYOK sem editar o config
            # partilhado. Herdamos o `config.json` real do PicoClaw para o agent ter as mesmas
            # tools (exec, skills, web, web_fetch, etc.) que o gateway — sem isto, o agente
            # cai em "Tool not found tool=shell" e devolve respostas degradadas sem JSON.
            base_cfg = _read_picoclaw_base_config(docker_bin, docker_container)
            config_json, security_yaml = _picoclaw_byok_overlay_files(
                prov, model, key, base_config=base_cfg
            )
            try:
                _entry = json.loads(config_json)["model_list"][0]
                logger.warning(
                    "PicoClaw BYOK overlay: provider=%s byok_model=%r entry_model=%r api_base=%s",
                    prov,
                    model,
                    _entry.get("model"),
                    _entry.get("api_base", ""),
                )
            except Exception:
                pass
            for k, v in env_vars.items():
                cmd.extend(["-e", f"{k}={v}"])
            cmd.extend(
                [
                    "-e",
                    f"PIC_BYOK_CONFIG={config_json}",
                    "-e",
                    f"PIC_BYOK_SECURITY={security_yaml}",
                    docker_container,
                    "sh",
                    "-lc",
                    _PICOCLAW_DOCKER_BYOK_OVERLAY_SCRIPT,
                    "picoclaw-byok",
                    prompt,
                ]
            )
        else:
            cmd.extend(
                [
                    docker_container,
                    "picoclaw",
                    "agent",
                    "--no-color",
                    "-m",
                    prompt,
                ]
            )
    else:
        cmd = [picoclaw_bin, "agent", "--no-color"]
        if inject_byok:
            cmd.extend(["--model", _picoclaw_cli_model_name(prov, model)])
        cmd.extend(["-m", prompt])
    try:
        p = subprocess.run(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=max(15, int(timeout_sec)),
        )
    except FileNotFoundError:
        if docker_container:
            return PicoClawRetentionResult(
                False,
                None,
                "docker_cli_not_found",
                "CLI `docker` não encontrada no PATH. Instale o cliente Docker na imagem da API ou monte o socket "
                "e use um binário estático; ver docker-compose.picoclaw.yml.",
            )
        return PicoClawRetentionResult(
            False,
            None,
            "picoclaw_not_installed",
            "Binário `picoclaw` não encontrado no PATH. Instale/rode o PicoClaw localmente e configure PICOCLAW_BIN se necessário.",
        )
    except subprocess.TimeoutExpired:
        return PicoClawRetentionResult(False, None, "picoclaw_timeout", "Timeout ao aguardar PicoClaw processar o vídeo.")
    except Exception as e:
        return PicoClawRetentionResult(False, None, "picoclaw_exec_failed", str(e)[:500])

    out = (p.stdout or "").strip()
    if p.returncode != 0:
        llm_err = _classify_picoclaw_llm_api_error(out)
        if llm_err:
            reason, msg = llm_err
            return PicoClawRetentionResult(False, None, reason, msg)
        cfg_err = _classify_picoclaw_gateway_config_error(out)
        if cfg_err:
            reason, msg = cfg_err
            return PicoClawRetentionResult(False, None, reason, msg)
        if docker_container:
            classified = _classify_docker_exec_error(out)
            if classified:
                reason, msg = classified
                return PicoClawRetentionResult(False, None, reason, msg)
            detail = _short_cli_message(out) or f"docker exec saiu com código {p.returncode}."
            return PicoClawRetentionResult(False, None, "picoclaw_docker_exec_failed", detail)
        return PicoClawRetentionResult(
            False,
            None,
            "picoclaw_agent_nonzero",
            _short_cli_message(out) or f"picoclaw saiu com código {p.returncode}.",
        )

    obj = _extract_json_object(out)
    if not obj:
        llm_err = _classify_picoclaw_llm_api_error(out)
        if llm_err:
            reason, msg = llm_err
            return PicoClawRetentionResult(False, None, reason, msg)
        cfg_err = _classify_picoclaw_gateway_config_error(out)
        if cfg_err:
            reason, msg = cfg_err
            return PicoClawRetentionResult(False, None, reason, msg)
        # Caímos em picoclaw_no_json: o agent terminou com rc=0 mas sem JSON estruturado.
        # Logar o tail do output cru (sem ANSI, newlines escapados) ajuda a ver o que o
        # LLM realmente disse (`grep` corta por linha, daí o escape).
        try:
            _stripped = _strip_ansi(out)
            _tail = _stripped[-2000:].replace("\n", "\\n").replace("\r", "")
            logger.warning(
                "PicoClaw agent output (no_json) bytes=%d tail=%s",
                len(_stripped),
                _tail,
            )
        except Exception:
            pass
        return PicoClawRetentionResult(
            False,
            None,
            "picoclaw_no_json",
            _short_cli_message(out) or "Sem output.",
        )
    ok, why = _validate_retention_payload(obj)
    if not ok:
        return PicoClawRetentionResult(False, obj, why, "PicoClaw não retornou beats estruturados com tempos.")
    return PicoClawRetentionResult(True, obj, "success", "")

