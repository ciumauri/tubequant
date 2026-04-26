"""Carrega DNA de nicho (JSON) e resolve perfil a partir do texto de system instruction ou chave explícita."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional

from app.llm.domain.runpod_refinery import NicheDNA

logger = logging.getLogger(__name__)

_CATALOG_PATH = Path(__file__).resolve().parents[2] / "config" / "niche_dna_shield.json"

_NICHE_HINT_PATTERNS = (
    # Expert / prefix EN
    (re.compile(r"MUST fit ONLY:\s*(.+?)(?:\.|\n|$)", re.I | re.S), None),
    (re.compile(r"ONLY:\s*(.+?)(?:\.|\n|$)", re.I | re.S), None),
    # PT
    (re.compile(r"APENAS em:\s*(.+?)(?:\.|\n|$)", re.I | re.S), None),
    (re.compile(r"ADERÊNCIA AO NICHO[^:]*:\s*(.+?)(?:\.|\n|PROIBIDO|$)", re.I | re.S), None),
    # ES
    (re.compile(r"SOLO en:\s*(.+?)(?:\.|\n|$)", re.I | re.S), None),
    (re.compile(r"NICHO \(OBLIGATORIO\)[^:]*:\s*(.+?)(?:\.|\n|PROHIBIDO|$)", re.I | re.S), None),
)

_KEYWORD_TO_DNA: tuple[tuple[tuple[str, ...], str], ...] = (
    (("finanç", "patrim", "invest", "dividend", "bolsa", "selic", "juros"), "FINANCAS_ESTOICO"),
    (("tech", "código", "dev", "software", "backend", "api", "deploy", "infra"), "TECH_OUTLIER"),
    (("disciplina", "hábito", "rotina", "masculino", "alto desempenho", "execução"), "LIFESTYLE_MASCULINO"),
    (("document", "mistério", "curiosidade", "evidência", "descoberta"), "CURIOSIDADES_DOCUMENTARIO"),
)


def load_niche_dna_catalog() -> Dict[str, Dict[str, Any]]:
    if not _CATALOG_PATH.exists():
        logger.warning("niche_dna_shield.json não encontrado em %s", _CATALOG_PATH)
        return {}
    try:
        with _CATALOG_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.warning("Falha ao carregar niche_dna_shield.json: %s", exc)
        return {}


def extract_niche_descriptor_from_system_instruction(system_instruction: Optional[str]) -> str:
    if not (system_instruction or "").strip():
        return ""
    text = system_instruction.strip()
    for rx, _ in _NICHE_HINT_PATTERNS:
        m = rx.search(text)
        if m:
            return m.group(1).strip()
    return ""


def _infer_dna_key_from_descriptor(descriptor: str) -> Optional[str]:
    low = descriptor.lower()
    for keywords, key in _KEYWORD_TO_DNA:
        if any(k in low for k in keywords):
            return key
    return None


def resolve_niche_dna(
    *,
    system_instruction: Optional[str],
    explicit_key: Optional[str] = None,
) -> NicheDNA:
    """
    Resolve o perfil de DNA: chave explícita (custom_settings) > inferência pelo descritor de nicho
    no system instruction > GENERAL_OUTLIER.
    """
    catalog = load_niche_dna_catalog()
    key = (explicit_key or "").strip().upper() or None
    if key and key not in catalog:
        key = None
    if not key:
        desc = extract_niche_descriptor_from_system_instruction(system_instruction)
        key = _infer_dna_key_from_descriptor(desc) or "GENERAL_OUTLIER"
    raw = catalog.get(key) or catalog.get("GENERAL_OUTLIER") or {}
    return NicheDNA(
        key=key or "GENERAL_OUTLIER",
        name=str(raw.get("name") or key or "Outlier"),
        style=str(raw.get("style") or ""),
        allowed_terms=list(raw.get("allowed_terms") or []),
        forbidden=list(raw.get("forbidden") or []),
    )


def count_forbidden_hits(text: str, forbidden: list[str]) -> int:
    if not text or not forbidden:
        return 0
    low = text.lower()
    n = 0
    for term in forbidden:
        t = (term or "").strip().lower()
        if len(t) >= 2 and t in low:
            n += low.count(t)
    return n
