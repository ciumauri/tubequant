"""
Validação pós-LLM do roteiro modelado contra beats PicoClaw (orçamento de palavras por batida).

Usa apenas dados determinísticos: lista `beats` do payload de retenção + mesma curva WPS que
`generate_script_impl` / `_compute_retention_word_budget`. Não faz parsing do texto do prompt.

Contrato pensado para metadata/API e futura alfândega antes do TTS segmentado.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from app.services.script_sync import parse_picoclaw_inline_beats

# Igual a `generate_script_impl` / `_compute_retention_word_budget(beats[:24], ...)`.
_MAX_BEATS_RETENTION = 24

# Espelha `app.api.llm._RETENTION_WPS_BY_LANG` — mantido em sync manualmente (evita import circular).
_RETENTION_WPS_BY_LANG: dict[str, float] = {
    "pt": 2.4,
    "es": 2.5,
    "en": 2.6,
    "fr": 2.4,
    "it": 2.5,
    "de": 2.2,
    "hi": 3.0,
    "ur": 3.0,
    "ja": 2.7,
    "zh": 2.7,
    "ko": 2.6,
}


def _retention_wps_for(language: str) -> float:
    code = (language or "").strip().lower()
    if not code:
        return 2.5
    head = code.split("-", 1)[0]
    return _RETENTION_WPS_BY_LANG.get(head, 2.5)


def _seconds_from_beat_value(v: Any) -> float | None:
    """Aceita seg numéricos ou \"mm:ss\" / \"hh:mm:ss\" (espelha llm._retention_seconds_from_value)."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return None
    if ":" in s:
        try:
            parts = s.split(":")
            secs = 0.0
            for p in parts:
                secs = secs * 60.0 + float(p)
            return secs
        except (TypeError, ValueError):
            return None
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


_TS_LINE_RE = re.compile(
    r"^\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s+",
    re.MULTILINE,
)

_STRUCTURAL_MARKER_ONLY = re.compile(r"^\s*\[[^\]]+\]\s*$")
_MD_HEADING = re.compile(r"^\s*#+\s")
_PRODUCTION_NOTE_PREFIX = re.compile(
    r"^\s*(?:"
    r"nota(?:\s+de\s+produ(?:ção|ao))?\s*:|"
    r"note\s*:|notas\s*:|"
    r"produç(?:ão|ao)\s*:|production\s*:|"
    r"b-?roll\s*:|stock\s*:|sfx\s*:|"
    r"transi(?:ção|ca)o\s*:|transition\s*:|cut\s*:|corte\s*:|overlay\s*:|lower\s*third\s*:)",
    re.I,
)
_LINE_SEP_ONLY = re.compile(r"^[\s\-–—\*•·]+$")


def _is_structural_or_production_line(line: str) -> bool:
    """Ignora marcadores soltos, notas de produção e linhas-título sem pontuação de frase."""
    t = line.strip()
    if not t:
        return True
    if _STRUCTURAL_MARKER_ONLY.match(t):
        return True
    if _MD_HEADING.match(t):
        return True
    if _PRODUCTION_NOTE_PREFIX.match(t):
        return True
    if _LINE_SEP_ONLY.match(t):
        return True
    words = t.split()
    if len(words) <= 4 and len(t) <= 48:
        if re.match(r"^[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9\s\-–—:]+$", t) and not re.search(r"[.!?]", t):
            return True
    return False


def _count_non_structural_words(block: str) -> int:
    """Palavras fora de linhas puramente estruturais (reduz falsos ERR_ORPHAN_TEXT)."""
    n = 0
    for line in block.replace("\r\n", "\n").split("\n"):
        if _is_structural_or_production_line(line):
            continue
        n += len(line.split())
    return n


def validate_script_retention(
    raw_script: str,
    reference_retention_beats: dict[str, Any] | None,
    language: str,
    *,
    overflow_tolerance: float = 0.15,
    underflow_warning_ratio: float = 0.30,
) -> dict[str, Any]:
    """
    Compara parágrafos com marcadores `m:ss-mm:ss` no roteiro contra os beats PicoClaw.

    Retorna dict JSON-serializável com is_valid, códigos de erro, segmentos e relatório.
    """
    empty: dict[str, Any] = {
        "is_valid": True,
        "skipped": True,
        "reason": "no_retention_beats",
        "error_codes": [],
        "failed_beat_indices": [],
        "segments": [],
        "error_report": "",
    }

    if not reference_retention_beats or not isinstance(reference_retention_beats, dict):
        return empty

    beats_raw = reference_retention_beats.get("beats")
    if not isinstance(beats_raw, list) or len(beats_raw) < 1:
        return {**empty, "reason": "beats_empty"}

    beats: list[dict[str, Any]] = [
        b for b in beats_raw[:_MAX_BEATS_RETENTION] if isinstance(b, dict)
    ]
    if not beats:
        return {**empty, "reason": "beats_invalid"}

    wps = _retention_wps_for(language)
    targets: list[dict[str, Any]] = []
    for i, b in enumerate(beats):
        s = _seconds_from_beat_value(b.get("start"))
        e = _seconds_from_beat_value(b.get("end"))
        if s is None or e is None or e <= s:
            targets.append(
                {
                    "index": i,
                    "target_duration_sec": 0.0,
                    "target_words": 0,
                    "parse_ok": False,
                }
            )
            continue
        dur = float(e - s)
        tw = max(4, int(round(dur * wps)))
        targets.append(
            {
                "index": i,
                "target_duration_sec": dur,
                "target_words": tw,
                "parse_ok": True,
            }
        )

    script = (raw_script or "").strip()
    parsed_segments = parse_picoclaw_inline_beats(script)

    error_codes: list[str] = []
    failed_indices: list[int] = []
    segments_out: list[dict[str, Any]] = []

    if any(not t["parse_ok"] for t in targets):
        error_codes.append("ERR_PARSE_TIMESTAMP")

    if len(parsed_segments) != len(beats):
        error_codes.append("ERR_BEAT_COUNT_MISMATCH")

    # Texto "órfão": linhas com substância fora de blocos mm:ss-mm:ss (heurística leve)
    stripped_ts = _TS_LINE_RE.sub("", script)
    stripped_blocks = re.sub(
        r"(?i)\[(GANCHO|DESENVOLVIMENTO|CONTEÚDO PRINCIPAL|CONTEUDO PRINCIPAL|FECHAMENTO)\]\s*",
        "",
        stripped_ts,
    )
    orphan_words = _count_non_structural_words(stripped_blocks)
    orphan_threshold = max(12, int(sum(t["target_words"] for t in targets) * 0.03))
    if orphan_words > orphan_threshold and len(parsed_segments) < len(beats):
        error_codes.append("ERR_ORPHAN_TEXT")

    n = min(len(parsed_segments), len(beats))
    has_overflow = False

    for i in range(n):
        tl, body = parsed_segments[i]
        tw = targets[i]["target_words"] if targets[i]["parse_ok"] else 0
        dur = targets[i]["target_duration_sec"]
        wc = len(body.split()) if body else 0
        if tw <= 0:
            status: Literal["PASS", "FAIL", "WARNING"] = "PASS"
            delta_ratio = 0.0
            code = None
        else:
            delta_ratio = (wc - tw) / float(tw)
            if delta_ratio > overflow_tolerance:
                status = "FAIL"
                code = "ERR_OVERFLOW_BEAT"
                has_overflow = True
                failed_indices.append(i)
                if "ERR_OVERFLOW_BEAT" not in error_codes:
                    error_codes.append("ERR_OVERFLOW_BEAT")
            elif delta_ratio < -underflow_warning_ratio:
                status = "WARNING"
                code = "WARN_UNDERFLOW_BEAT"
            else:
                status = "PASS"
                code = None

        est_audio_sec = wc / wps if wps > 0 else 0.0

        segments_out.append(
            {
                "beat_index": i,
                "timestamp": tl,
                "text": body.strip(),
                "target_duration_sec": round(dur, 2),
                "target_words": tw,
                "actual_words": wc,
                "delta_ratio": round(delta_ratio, 4),
                "estimated_speech_sec": round(est_audio_sec, 2),
                "status": status,
                "code": code,
            }
        )

    if len(parsed_segments) > len(beats):
        error_codes.append("ERR_BEAT_COUNT_MISMATCH")
        for j in range(len(beats), len(parsed_segments)):
            tl, body = parsed_segments[j]
            segments_out.append(
                {
                    "beat_index": j,
                    "timestamp": tl,
                    "text": body.strip(),
                    "target_duration_sec": None,
                    "target_words": None,
                    "actual_words": len(body.split()) if body else 0,
                    "delta_ratio": None,
                    "estimated_speech_sec": None,
                    "status": "FAIL",
                    "code": "ERR_EXTRA_SEGMENT",
                }
            )

    is_valid = not has_overflow and "ERR_BEAT_COUNT_MISMATCH" not in error_codes and "ERR_PARSE_TIMESTAMP" not in error_codes

    tips: list[str] = []
    if "ERR_OVERFLOW_BEAT" in error_codes:
        tips.append(
            "Reduzir palavras nos beats marcados como FAIL até ficarem dentro do ALVO "
            f"(tolerância +{int(overflow_tolerance * 100)}%)."
        )
    if "ERR_BEAT_COUNT_MISMATCH" in error_codes:
        tips.append(
            "Garantir um parágrafo com m:ss-mm:ss por batida PicoClaw, na mesma ordem dos beats."
        )
    if "ERR_ORPHAN_TEXT" in error_codes:
        tips.append("Incluir texto solto dentro de um bloco com marcador de tempo ou remover redundância.")

    error_report = " ".join(tips)

    return {
        "is_valid": bool(is_valid),
        "skipped": False,
        "language": language,
        "wps_used": wps,
        "overflow_tolerance": overflow_tolerance,
        "underflow_warning_ratio": underflow_warning_ratio,
        "error_codes": list(dict.fromkeys(error_codes)),
        "failed_beat_indices": failed_indices,
        "segments": segments_out,
        "error_report": error_report,
        "parsed_segment_count": len(parsed_segments),
        "beat_count": len(beats),
    }
