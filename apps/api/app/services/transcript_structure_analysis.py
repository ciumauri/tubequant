"""
Análise determinística de transcrições (legendas) para ritmo de edição e pistas de estrutura.
Usado na Modelagem de Canal — sem substituir o pipeline mirror completo (/api/script-modeling/mirror).
"""

from __future__ import annotations

from statistics import median
from typing import Any


def _word_count(text: str) -> int:
    return len((text or "").split())


def analyze_transcript_structure(segments: list[dict[str, Any]], *, hook_window_sec: float = 45.0) -> dict[str, Any]:
    """
    segments: lista de dicts com start, end, text (como youtube_transcript_service).

    Retorna métricas de ritmo e heurísticas de “blocos” para orientar o criador.
    """
    if not segments:
        return {
            "total_duration_sec": 0.0,
            "segment_count": 0,
            "median_segment_duration_sec": 0.0,
            "segments_per_minute": 0.0,
            "pacing_label": "unknown",
            "hook_window_sec": hook_window_sec,
            "words_in_hook_ratio": 0.0,
            "total_words": 0,
            "hints": [],
        }

    durations: list[float] = []
    total_dur = 0.0
    for s in segments:
        try:
            start = float(s.get("start", 0))
            end = float(s.get("end", start))
        except (TypeError, ValueError):
            continue
        d = max(0.0, end - start)
        durations.append(d)
        total_dur = max(total_dur, end)

    seg_count = len(durations)
    med_dur = float(median(durations)) if durations else 0.0
    spm = (seg_count / (total_dur / 60.0)) if total_dur > 1 else 0.0

    if med_dur < 4.0 and spm > 22:
        pacing_label = "fast_cuts"
    elif med_dur > 12.0 or spm < 7:
        pacing_label = "slow_paced"
    else:
        pacing_label = "moderate"

    total_words = 0
    hook_words = 0
    for s in segments:
        text = str(s.get("text") or "").strip()
        wc = _word_count(text)
        total_words += wc
        try:
            start = float(s.get("start", 0))
            end = float(s.get("end", start))
        except (TypeError, ValueError):
            continue
        if end <= 0 and start <= 0:
            continue
        # Palavras cuja maior parte do segmento cai dentro da janela do gancho
        if start < hook_window_sec:
            overlap_end = min(end, hook_window_sec)
            overlap_start = max(start, 0.0)
            if overlap_end > overlap_start and end > start:
                frac = (overlap_end - overlap_start) / (end - start)
                hook_words += int(wc * frac)

    hook_ratio = (hook_words / total_words) if total_words > 0 else 0.0

    hints: list[str] = []
    if hook_ratio >= 0.14:
        hints.append(
            "Alta densidade de fala nos primeiros ~45s: compatível com gancho forte no início "
            "(valide assistindo o vídeo; não confunda com silêncio visual)."
        )
    elif hook_ratio < 0.06 and total_dur > 120:
        hints.append(
            "Abertura com menos texto falado nos primeiros ~45s: pode ser gancho visual/música "
            "ou entrada lenta — alinhe cortes e B-roll ao assistir."
        )

    if pacing_label == "fast_cuts":
        hints.append(
            "Legendas muito fragmentadas: padrão típico de cortes frequentes / ritmo acelerado. "
            "Ao gerar roteiro, favoreça frases curtas e beats rápidos no corpo do vídeo."
        )
    elif pacing_label == "slow_paced":
        hints.append(
            "Segmentos de legenda mais longos: ritmo mais pausado. Evite montagem hiper-rápida "
            "se quiser parecer nativo neste nicho."
        )
    else:
        hints.append("Ritmo de edição moderado em relação à média de transcrições analisadas.")

    hints.append(
        "Estrutura em 4 blocos (Gancho → Problema → Solução → CTA) deve ser validada no vídeo; "
        "use estas métricas como apoio, não como rótulo definitivo."
    )

    return {
        "total_duration_sec": round(total_dur, 2),
        "segment_count": seg_count,
        "median_segment_duration_sec": round(med_dur, 2),
        "segments_per_minute": round(spm, 2),
        "pacing_label": pacing_label,
        "hook_window_sec": hook_window_sec,
        "words_in_hook_ratio": round(hook_ratio, 4),
        "total_words": total_words,
        "hints": hints,
    }
