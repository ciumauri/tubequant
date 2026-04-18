"""
Adapter de dupla passagem: Qwen 3 (geração) + IBM Granite (sanitização instruct),
com prefixo [STRICT MODE], seed aleatório e DNA de nicho.
"""
from __future__ import annotations

import logging
import random
from typing import Any, Dict, Optional, Tuple

from app.llm.application.niche_dna_service import count_forbidden_hits, resolve_niche_dna
from app.llm.domain.runpod_refinery import NicheDNA, RunPodRefineryError
from app.llm.infrastructure.runpod_job_client import (
    RunPodServerlessJobClient,
    coerce_runpod_full_job_response,
    runpod_response_debug_snippet,
)

logger = logging.getLogger(__name__)

_STRICT_PREFIX = "[STRICT MODE: NO CROSS-CONTEXT METAPHORS. USE ONLY {niche} TERMINOLOGY]\n\n"


def _build_qwen_prompt(
    *,
    user_prompt: str,
    system_instruction: str,
    niche_descriptor: str,
) -> str:
    niche = (niche_descriptor or "the user's niche").strip()
    strict = _STRICT_PREFIX.format(niche=niche)
    sys_blk = (system_instruction or "").strip()
    if sys_blk:
        return f"{strict}{sys_blk}\n\n---\n\n{user_prompt.strip()}"
    return f"{strict}{user_prompt.strip()}"


def _granite_sanitizer_system(dna: NicheDNA) -> str:
    return (
        "You are a ruthless chief editor. Your only task is to sanitize the user script for this channel niche.\n\n"
        f"NICHE NAME: {dna.name}\n"
        f"VOICE / STYLE TARGET: {dna.style}\n\n"
        "CLEANUP RULES:\n"
        f"- Remove or rewrite ANY metaphor, example, or vocabulary that matches this forbidden list "
        f"(case-insensitive, including partial phrases): {dna.forbidden_csv()}\n"
        "- Replace generic AI clichés ('in today's journey', 'it is crucial', 'fascinating', 'buckle up') "
        "with plain, human, direct language in the same language as the script.\n"
        "- Preserve technical substance, numbers, and narrative rhythm.\n"
        "- Return ONLY the final cleaned script text. No preamble, no commentary, no markdown fences."
    )


class RunPodDualPassScriptAdapter:
    """Porta de infraestrutura: orquestra Qwen → (opcional) Granite + retry leve do Qwen."""

    def __init__(
        self,
        *,
        api_key: str,
        serverless_base_url: str,
        qwen_endpoint_id: str,
        granite_endpoint_id: str,
        dual_pass: bool,
        use_runsync: bool,
        runsync_wait_ms: int,
        http_timeout_seconds: float,
        qwen_top_p: float,
        qwen_top_k: int,
        granite_temperature: float,
        granite_top_p: float,
        poll_interval_seconds: float,
        poll_timeout_seconds: float,
        max_regenerate_on_contamination: int = 1,
    ) -> None:
        self._client = RunPodServerlessJobClient(
            api_key=api_key,
            serverless_base_url=serverless_base_url,
        )
        self._qwen_ep = qwen_endpoint_id
        self._granite_ep = granite_endpoint_id
        self._dual = dual_pass
        self._use_runsync = use_runsync
        self._runsync_wait_ms = runsync_wait_ms
        self._http_timeout = http_timeout_seconds
        self._qwen_top_p = qwen_top_p
        self._qwen_top_k = qwen_top_k
        self._granite_temp = granite_temperature
        self._granite_top_p = granite_top_p
        self._poll_interval = poll_interval_seconds
        self._poll_timeout = poll_timeout_seconds
        self._max_regen = max_regenerate_on_contamination

    def complete(
        self,
        *,
        user_prompt: str,
        system_instruction: Optional[str],
        niche_descriptor: str,
        explicit_dna_key: Optional[str],
        max_tokens: int,
        qwen_temperature: float,
        granite_max_tokens: Optional[int] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        dna = resolve_niche_dna(
            system_instruction=system_instruction,
            explicit_key=explicit_dna_key,
        )
        meta: Dict[str, Any] = {
            "runpod_dna_key": dna.key,
            "runpod_dual_pass": self._dual,
            "runpod_qwen_endpoint": self._qwen_ep,
            "runpod_granite_endpoint": self._granite_ep,
        }

        def _qwen_once(temp: float, seed: int) -> str:
            full_prompt = _build_qwen_prompt(
                user_prompt=user_prompt,
                system_instruction=(system_instruction or ""),
                niche_descriptor=niche_descriptor or dna.name,
            )
            inp: Dict[str, Any] = {
                "prompt": full_prompt,
                "sampling_params": {
                    "max_tokens": max(256, min(int(max_tokens), 8192)),
                    "temperature": float(temp),
                    "top_p": float(self._qwen_top_p),
                    "top_k": int(self._qwen_top_k),
                    "seed": int(seed),
                },
            }
            raw = self._client.execute(
                self._qwen_ep,
                inp,
                use_runsync=self._use_runsync,
                runsync_wait_ms=self._runsync_wait_ms,
                runsync_timeout_seconds=self._http_timeout,
                poll_interval=self._poll_interval,
                poll_timeout_seconds=self._poll_timeout,
            )
            out = coerce_runpod_full_job_response(raw)
            if not out:
                raise RunPodRefineryError(
                    "Qwen RunPod devolveu output vazio (não encontrámos texto em `output` nem no raiz). "
                    f"Trecho JSON: {runpod_response_debug_snippet(raw)}"
                )
            return out

        seed = random.randint(1, 2_147_483_647)
        raw_script = _qwen_once(qwen_temperature, seed)
        meta["runpod_qwen_seed"] = seed

        if not self._dual or not (self._granite_ep or "").strip():
            meta["runpod_sanitized"] = False
            return raw_script, meta

        gmax = granite_max_tokens or max(512, min(int(max_tokens) + 512, 8192))
        messages = [
            {"role": "system", "content": _granite_sanitizer_system(dna)},
            {
                "role": "user",
                "content": "Clean this script (keep the same language as the script):\n\n" + raw_script,
            },
        ]
        g_inp: Dict[str, Any] = {
            "messages": messages,
            "sampling_params": {
                "max_tokens": gmax,
                "temperature": float(self._granite_temp),
                "top_p": float(self._granite_top_p),
                "seed": random.randint(1, 2_147_483_647),
            },
        }
        g_raw = self._client.execute(
            self._granite_ep,
            g_inp,
            use_runsync=self._use_runsync,
            runsync_wait_ms=self._runsync_wait_ms,
            runsync_timeout_seconds=self._http_timeout,
            poll_interval=self._poll_interval,
            poll_timeout_seconds=self._poll_timeout,
        )
        cleaned = coerce_runpod_full_job_response(g_raw)
        if not cleaned:
            logger.warning("Granite devolveu vazio; usando texto bruto do Qwen.")
            meta["runpod_sanitized"] = False
            meta["runpod_granite_empty_fallback"] = True
            return raw_script, meta

        meta["runpod_sanitized"] = True
        hits_after = count_forbidden_hits(cleaned, dna.forbidden)
        meta["runpod_forbidden_hits_after_granite"] = hits_after

        regen_left = self._max_regen
        current_raw = raw_script
        while hits_after > 0 and regen_left > 0:
            regen_left -= 1
            logger.info(
                "RunPod refinaria: ainda há termos proibidos após Granite (%d); regerando Qwen uma vez (temp baixa).",
                hits_after,
            )
            seed2 = random.randint(1, 2_147_483_647)
            current_raw = _qwen_once(0.2, seed2)
            meta["runpod_qwen_regen_seed"] = seed2
            g_inp["messages"] = [
                {"role": "system", "content": _granite_sanitizer_system(dna)},
                {
                    "role": "user",
                    "content": "Clean this script (keep the same language as the script):\n\n" + current_raw,
                },
            ]
            g_inp["sampling_params"]["seed"] = random.randint(1, 2_147_483_647)
            g_raw2 = self._client.execute(
                self._granite_ep,
                g_inp,
                use_runsync=self._use_runsync,
                runsync_wait_ms=self._runsync_wait_ms,
                runsync_timeout_seconds=self._http_timeout,
                poll_interval=self._poll_interval,
                poll_timeout_seconds=self._poll_timeout,
            )
            cleaned = coerce_runpod_full_job_response(g_raw2) or current_raw
            hits_after = count_forbidden_hits(cleaned, dna.forbidden)
            meta["runpod_forbidden_hits_after_granite"] = hits_after

        return cleaned, meta
