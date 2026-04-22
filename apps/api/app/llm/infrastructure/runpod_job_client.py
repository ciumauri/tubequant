"""Cliente HTTP mínimo para RunPod Serverless (/runsync ou /run + /status)."""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional

import httpx

from app.llm.domain.runpod_refinery import RunPodRefineryError

logger = logging.getLogger(__name__)


def _join_token_list(toks: Any) -> str:
    if not isinstance(toks, list) or not toks:
        return ""
    return "".join(str(x) for x in toks if x is not None).strip()


def _text_from_choice_dict(ch0: Dict[str, Any]) -> str:
    """OpenAI chat, completions API, ou vLLM com lista `tokens` por chunk."""
    if not isinstance(ch0, dict):
        return ""
    toks = ch0.get("tokens")
    joined = _join_token_list(toks)
    if joined:
        return joined
    msg = ch0.get("message")
    if isinstance(msg, dict):
        c = msg.get("content")
        if isinstance(c, str) and c.strip():
            return c.strip()
    delta = ch0.get("delta")
    if isinstance(delta, dict):
        dc = delta.get("content")
        if isinstance(dc, str) and dc.strip():
            return dc.strip()
    tx = ch0.get("text")
    if isinstance(tx, str) and tx.strip():
        return tx.strip()
    if isinstance(tx, list):
        return _join_token_list(tx)
    return ""


def coerce_runpod_output_text(output: Any) -> str:
    """Normaliza o campo `output` das respostas RunPod (dict, lista, string)."""
    if output is None:
        return ""
    if isinstance(output, str):
        return output.strip()
    if isinstance(output, list):
        parts = []
        for item in output:
            if isinstance(item, dict) and "text" in item:
                t = item["text"]
                if isinstance(t, list):
                    parts.append("".join(str(x) for x in t))
                else:
                    parts.append(str(t))
            elif isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(_text_from_choice_dict(item))
        return "".join(parts).strip()
    if isinstance(output, dict):
        for k in (
            "text",
            "result",
            "generated_text",
            "output_text",
            "message",
            "content",
            "completion",
            "response",
        ):
            v = output.get(k)
            if isinstance(v, list) and v and isinstance(v[0], str):
                return "".join(v).strip()
            if isinstance(v, str) and v.strip():
                return v.strip()
        t = output.get("text")
        if isinstance(t, list):
            return "".join(str(x) for x in t).strip()
        if isinstance(t, str):
            return t.strip()
        ch = output.get("choices")
        if isinstance(ch, list) and ch:
            acc = ""
            for choice in ch:
                if isinstance(choice, dict):
                    acc += _text_from_choice_dict(choice)
            if acc.strip():
                return acc.strip()
        # alguns workers devolvem só {"output": "..."} aninhado
        inner = output.get("output")
        if inner is not None and inner is not output:
            return coerce_runpod_output_text(inner)
        # Nunca devolver str(dict) — quebrava parsers de ideias/roteiro na camada acima.
        return ""
    return str(output).strip()


def coerce_runpod_full_job_response(data: Any) -> str:
    """
    Extrai texto do JSON completo de /runsync ou /status (vários templates do hub
    colocam o texto em `output`, no raiz, ou em `output` como lista de chunks).
    """
    if not isinstance(data, dict):
        return coerce_runpod_output_text(data)
    t = coerce_runpod_output_text(data.get("output"))
    if t:
        return t
    for k in ("text", "result", "completion", "generated_text", "message", "content", "response"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, list) and v and all(isinstance(x, str) for x in v):
            return "".join(v).strip()
    o = data.get("output")
    if isinstance(o, list) and o:
        parts: list[str] = []
        for item in o:
            if isinstance(item, str):
                parts.append(item)
            else:
                parts.append(coerce_runpod_output_text(item))
        joined = "".join(parts).strip()
        if joined:
            return joined
    return ""


def runpod_response_debug_snippet(data: Any, limit: int = 1200) -> str:
    try:
        return json.dumps(data, ensure_ascii=False)[:limit]
    except Exception:
        return repr(data)[:limit]


class RunPodServerlessJobClient:
    def __init__(
        self,
        *,
        api_key: str,
        serverless_base_url: str = "https://api.runpod.ai/v2",
    ) -> None:
        key = (api_key or "").strip()
        if not key:
            raise RunPodRefineryError("RunPod API key vazia.")
        self._headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        self._base = serverless_base_url.rstrip("/")

    def run_sync(
        self,
        endpoint_id: str,
        input_payload: Dict[str, Any],
        *,
        wait_ms: int = 300_000,
        timeout_seconds: float = 360.0,
    ) -> Dict[str, Any]:
        eid = (endpoint_id or "").strip()
        if not eid:
            raise RunPodRefineryError("endpoint_id RunPod vazio.")
        wait_ms = max(1000, min(int(wait_ms), 300_000))
        url = f"{self._base}/{eid}/runsync"
        params = {"wait": str(wait_ms)}
        body = {"input": input_payload}
        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                r = client.post(url, headers=self._headers, json=body, params=params)
        except httpx.RequestError as e:
            raise RunPodRefineryError(f"RunPod runsync rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodRefineryError(f"RunPod runsync HTTP {r.status_code}: {r.text[:800]}")
        try:
            data = r.json()
        except Exception as e:
            raise RunPodRefineryError(f"RunPod runsync JSON inválido: {e}") from e
        st = str(data.get("status") or "").strip().upper()
        if st in ("FAILED", "ERROR", "CANCELLED"):
            raise RunPodRefineryError(f"RunPod runsync job falhou: {data}")
        out_text = coerce_runpod_output_text(data.get("output"))
        if st == "COMPLETED":
            return data
        if not st and out_text:
            return data
        if not st and not out_text:
            raise RunPodRefineryError(f"RunPod runsync sem status nem output: {data}")
        raise RunPodRefineryError(f"RunPod runsync status inesperado ({st!r}): {data}")

    def run_then_poll(
        self,
        endpoint_id: str,
        input_payload: Dict[str, Any],
        *,
        poll_interval: float = 1.5,
        timeout_seconds: float = 360.0,
    ) -> Dict[str, Any]:
        eid = (endpoint_id or "").strip()
        if not eid:
            raise RunPodRefineryError("endpoint_id RunPod vazio.")
        url_run = f"{self._base}/{eid}/run"
        try:
            with httpx.Client(timeout=60.0) as client:
                r = client.post(url_run, headers=self._headers, json={"input": input_payload})
        except httpx.RequestError as e:
            raise RunPodRefineryError(f"RunPod /run rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodRefineryError(f"RunPod /run HTTP {r.status_code}: {r.text[:800]}")
        try:
            data = r.json()
        except Exception as e:
            raise RunPodRefineryError(f"RunPod /run JSON: {e}") from e
        job_id = data.get("id")
        if not job_id:
            raise RunPodRefineryError(f"RunPod /run sem id: {data}")
        deadline = time.monotonic() + max(30.0, timeout_seconds)
        url_st = f"{self._base}/{eid}/status/{job_id}"
        last: Dict[str, Any] = {}
        with httpx.Client(timeout=60.0) as client:
            while time.monotonic() < deadline:
                try:
                    sr = client.get(url_st, headers=self._headers)
                except httpx.RequestError as e:
                    raise RunPodRefineryError(f"RunPod /status rede: {e}") from e
                if sr.status_code >= 400:
                    raise RunPodRefineryError(f"RunPod /status HTTP {sr.status_code}: {sr.text[:500]}")
                try:
                    last = sr.json()
                except Exception as e:
                    raise RunPodRefineryError(f"RunPod /status JSON: {e}") from e
                st = (last.get("status") or "").upper()
                if st == "COMPLETED":
                    return last
                if st in ("FAILED", "ERROR", "CANCELLED"):
                    raise RunPodRefineryError(f"RunPod job falhou: {last}")
                time.sleep(max(0.3, poll_interval))
        raise RunPodRefineryError(f"RunPod timeout aguardando job {job_id}: último={last}")

    def execute(
        self,
        endpoint_id: str,
        input_payload: Dict[str, Any],
        *,
        use_runsync: bool,
        runsync_wait_ms: int,
        runsync_timeout_seconds: float,
        poll_interval: float,
        poll_timeout_seconds: float,
    ) -> Dict[str, Any]:
        if use_runsync:
            return self.run_sync(
                endpoint_id,
                input_payload,
                wait_ms=runsync_wait_ms,
                timeout_seconds=runsync_timeout_seconds,
            )
        return self.run_then_poll(
            endpoint_id,
            input_payload,
            poll_interval=poll_interval,
            timeout_seconds=poll_timeout_seconds,
        )
