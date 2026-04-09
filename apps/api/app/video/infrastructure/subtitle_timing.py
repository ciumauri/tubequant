from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable, List, Sequence


@dataclass
class SubtitleSegment:
    index: int
    start: float  # segundos
    end: float    # segundos
    text: str


_WS_RE = re.compile(r"\s+")
_CUE_SPLIT_RE = re.compile(r"(?<=[\.\!\?\;\:])\s+|(?<=,)\s+")


def _weight_for_text(text: str) -> float:
    """
    Peso aproximado de fala:
    - Palavras curtas (o, e, de) pesam pouco
    - Palavras maiores pesam mais (para não "correr" mais rápido que a narração)
    """
    words = [w for w in re.findall(r"\b[\w']+\b", text, flags=re.UNICODE) if w]
    if not words:
        return float(max(1, len(text)))
    total = 0.0
    for w in words:
        lw = len(w)
        if lw <= 2:
            total += 0.6
        elif lw <= 4:
            total += 1.0
        elif lw <= 7:
            total += 1.6
        else:
            total += 2.2
    return max(1.0, total)


def _two_line_wrap(text: str, *, max_line_chars: int = 24) -> str:
    """
    Força no máximo 2 linhas, quebrando no espaço mais próximo do meio.
    """
    t = _WS_RE.sub(" ", (text or "").strip())
    if not t:
        return ""
    if len(t) <= max_line_chars:
        return t
    if "\n" in t:
        parts = [p.strip() for p in t.splitlines() if p.strip()]
        t = " ".join(parts)
    if len(t) <= max_line_chars * 2:
        # Quebra no espaço mais próximo do meio
        mid = len(t) // 2
        left_space = t.rfind(" ", 0, mid)
        right_space = t.find(" ", mid)
        if left_space == -1 and right_space == -1:
            return t
        cut = left_space if (left_space != -1 and (right_space == -1 or (mid - left_space) <= (right_space - mid))) else right_space
        if cut and 1 < cut < len(t) - 1:
            return f"{t[:cut].strip()}\n{t[cut+1:].strip()}"
    return t


def wrap_subtitle_display_text(
    text: str,
    *,
    max_line_chars: int = 40,
    max_lines: int = 3,
) -> str:
    """
    Quebra para exibição (ASS/SRT): até max_lines linhas; excedente junta na última (não trunca).
    Mesma regra do commit a8c333f (Whisper: 3 linhas, 40 chars/linha).
    """
    if not text or max_lines < 1:
        return ""
    t = _WS_RE.sub(" ", (text or "").strip())
    if not t:
        return ""
    if len(t) <= max_line_chars:
        return t
    lines: List[str] = []
    rest = t
    while rest:
        if len(lines) >= max_lines:
            lines[-1] = lines[-1] + " " + rest
            break
        if len(rest) <= max_line_chars:
            lines.append(rest)
            break
        pos = rest.rfind(" ", 0, max_line_chars + 1)
        if pos <= 0:
            pos = rest.find(" ", max_line_chars)
        if pos <= 0:
            pos = max_line_chars
        lines.append(rest[:pos].strip())
        rest = rest[pos:].strip()
    return "\n".join(lines)


def split_paragraphs_into_cues(
    paragraphs: Iterable[str],
    *,
    max_chars: int = 45,
) -> List[str]:
    """
    Quebra parágrafos grandes em cues menores (sentenças) para evitar uma legenda gigante.
    """
    cues: List[str] = []
    for p in paragraphs:
        raw = _WS_RE.sub(" ", (p or "").strip())
        if not raw:
            continue

        parts = [s.strip() for s in _CUE_SPLIT_RE.split(raw) if s and s.strip()]
        if not parts:
            parts = [raw]

        buf = ""
        for s in parts:
            candidate = s if not buf else f"{buf} {s}"
            if len(candidate) <= max_chars:
                buf = candidate
                continue
            if buf:
                cues.append(_two_line_wrap(buf))
                buf = s
            else:
                # fallback: quebra hard por tamanho se uma sentença for enorme
                start = 0
                while start < len(s):
                    cues.append(_two_line_wrap(s[start : start + max_chars].strip()))
                    start += max_chars
                buf = ""
        if buf:
            cues.append(_two_line_wrap(buf))

    return [c for c in cues if c]


def _format_timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h = ms // (3600 * 1000)
    ms %= 3600 * 1000
    m = ms // (60 * 1000)
    ms %= 60 * 1000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _parse_srt_time(time_str: str) -> float:
    """Converte string SRT (HH:MM:SS,mmm) para segundos."""
    time_str = time_str.strip().replace(",", ".")
    parts = time_str.split(":")
    if len(parts) != 3:
        return 0.0
    h, m = int(parts[0]), int(parts[1])
    s = float(parts[2])
    return h * 3600 + m * 60 + s


def parse_srt_file(path: str) -> List[SubtitleSegment]:
    """
    Lê um arquivo .srt e retorna lista de SubtitleSegment.
    Útil para validar SRT gerado.
    """
    segments: List[SubtitleSegment] = []
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    blocks = re.split(r"\n\s*\n", content.strip())
    for block in blocks:
        lines = [ln.strip() for ln in block.strip().split("\n") if ln.strip()]
        if len(lines) < 3:
            continue
        try:
            idx = int(lines[0])
            timing = lines[1]
            text = " ".join(lines[2:])
            m = re.match(
                r"(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})",
                timing,
            )
            if m:
                start = _parse_srt_time(m.group(1))
                end = _parse_srt_time(m.group(2))
                segments.append(SubtitleSegment(index=idx, start=start, end=end, text=text))
        except (ValueError, IndexError):
            continue
    return segments


def build_subtitle_segments_from_paragraphs(
    paragraphs: Iterable[str],
    total_duration: float,
    *,
    min_segment_duration: float = 1.0,
    max_segment_duration: float = 10.0,
) -> List[SubtitleSegment]:
    """
    Gera segmentos de legenda distribuindo o tempo proporcionalmente ao tamanho do texto.

    - `total_duration`: duração total (segundos) do áudio/vídeo.
    - Estratégia leve: peso = número de caracteres de cada parágrafo.
    """
    paras = [p.strip() for p in paragraphs if p and p.strip()]
    if not paras or total_duration <= 0:
        return []

    weights = [_weight_for_text(p) for p in paras]
    total_weight = float(sum(weights)) or 1.0

    # Trabalhar em ms para evitar gaps por arredondamento.
    total_ms = int(round(total_duration * 1000))
    current_ms = 0
    segments: List[SubtitleSegment] = []
    min_ms = int(round(min_segment_duration * 1000))
    max_ms = int(round(max_segment_duration * 1000))

    for idx, (p, w) in enumerate(zip(paras, weights), start=1):
        raw_ms = int(round(total_ms * (w / total_weight)))
        dur_ms = max(min_ms, min(max_ms, raw_ms))
        start_ms = current_ms
        end_ms = min(total_ms, start_ms + dur_ms)
        if end_ms <= start_ms:
            continue
        segments.append(
            SubtitleSegment(
                index=idx,
                start=start_ms / 1000.0,
                end=end_ms / 1000.0,
                text=p,
            )
        )
        current_ms = end_ms
        if current_ms >= total_ms:
            break

    if segments:
        last = segments[-1]
        if int(round(last.end * 1000)) < total_ms:
            segments[-1] = SubtitleSegment(
                index=last.index,
                start=last.start,
                end=total_ms / 1000.0,
                text=last.text,
            )

    return segments


def validate_srt_segments(segments: Iterable[SubtitleSegment]) -> List[str]:
    """
    Valida segmentos SRT: sequenciais, sem sobreposição, start < end.
    Retorna lista de mensagens de erro (vazia se OK).
    """
    seg_list = list(segments)
    errors: List[str] = []
    for i, seg in enumerate(seg_list):
        if seg.start >= seg.end:
            errors.append(f"Segmento {seg.index}: start ({seg.start}) >= end ({seg.end})")
        if seg.end - seg.start <= 0:
            errors.append(f"Segmento {seg.index}: duração zero ou negativa")
        if i > 0:
            prev = seg_list[i - 1]
            if seg.start < prev.end - 0.01:  # tolerância 10ms
                errors.append(
                    f"Segmento {seg.index}: sobreposição com {prev.index} "
                    f"(start={seg.start:.2f} < prev.end={prev.end:.2f})"
                )
        if not (seg.text or "").strip():
            errors.append(f"Segmento {seg.index}: texto vazio")
    return errors


def write_srt_file_from_segments(segments: Iterable[SubtitleSegment], path: str) -> str:
    """
    Escreve um arquivo .srt a partir dos segmentos calculados.
    """
    seg_list = list(segments)
    if not seg_list:
        return path

    errors = validate_srt_segments(seg_list)
    if errors:
        import logging
        logging.getLogger(__name__).warning(
            "SRT com problemas de timing: %s", "; ".join(errors[:5])
        )

    lines: list[str] = []
    for seg in seg_list:
        start_ts = _format_timestamp(seg.start)
        end_ts = _format_timestamp(seg.end)
        lines.append(str(seg.index))
        lines.append(f"{start_ts} --> {end_ts}")
        lines.append(seg.text)
        lines.append("")

    content = "\n".join(lines).rstrip() + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def write_ass_simple_segments(
    segments: Sequence[SubtitleSegment],
    path: str,
    *,
    font_size: int = 52,
    primary_color_ass: str = "&H0000FFFF",
    margin_v: int = 88,
    outline: int = 5,
    max_line_chars: int = 40,
    max_display_lines: int = 3,
) -> str:
    """
    Uma linha de legenda por segmento (texto completo no intervalo start–end).
    Sem highlight palavra-a-palavra — leitura contínua, estilo canal dark.
    Quebra de texto alinhada ao Whisper (40 chars, até 3 linhas, sem cortar).
    """
    seg_list = [s for s in segments if (s.text or "").strip() and s.end > s.start]
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1920\n"
        "PlayResY: 1080\n"
        "ScaledBorderAndShadow: yes\n"
        "WrapStyle: 2\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Base,Montserrat ExtraBold,{font_size},{primary_color_ass},{primary_color_ass},&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,{outline},0,2,0,0,{margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    if not seg_list:
        with open(path, "w", encoding="utf-8") as f:
            f.write(header)
        return path

    lines: List[str] = []
    for seg in seg_list:
        start_ts = _format_ass_time(seg.start)
        end_ts = _format_ass_time(max(seg.end, seg.start + 0.08))
        text = _ass_escape(
            wrap_subtitle_display_text(
                (seg.text or "").strip(),
                max_line_chars=max_line_chars,
                max_lines=max_display_lines,
            )
        )
        if not text:
            continue
        lines.append(f"Dialogue: 0,{start_ts},{end_ts},Base,,0,0,0,,{text}")

    with open(path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(lines))
        f.write("\n")
    return path


def _format_ass_time(seconds: float) -> str:
    """
    Formato ASS: H:MM:SS.CC (centiseconds).
    """
    if seconds < 0:
        seconds = 0.0
    cs = int(round(seconds * 100.0))
    h = cs // (3600 * 100)
    cs %= 3600 * 100
    m = cs // (60 * 100)
    cs %= 60 * 100
    s = cs // 100
    cc = cs % 100
    return f"{h:d}:{m:02d}:{s:02d}.{cc:02d}"


def _ass_escape(text: str) -> str:
    # Escape minimo: caracteres que quebram tags.
    return (text or "").replace("{", r"\{").replace("}", r"\}")


def verify_srt_file(path: str) -> dict:
    """
    Lê um arquivo SRT, valida e retorna resumo.
    Uso: from app.video.infrastructure.subtitle_timing import verify_srt_file; print(verify_srt_file("/tmp/foo.srt"))
    """
    import os
    if not os.path.isfile(path):
        return {"ok": False, "error": f"Arquivo não encontrado: {path}"}
    segments = parse_srt_file(path)
    errors = validate_srt_segments(segments)
    info = {
        "ok": len(errors) == 0,
        "path": path,
        "total_segments": len(segments),
        "errors": errors,
    }
    if segments:
        info["first"] = {"index": segments[0].index, "start": segments[0].start, "end": segments[0].end, "text": (segments[0].text[:50] + "…") if len(segments[0].text) > 50 else segments[0].text}
        info["last"] = {"index": segments[-1].index, "start": segments[-1].start, "end": segments[-1].end, "text": (segments[-1].text[:50] + "…") if len(segments[-1].text) > 50 else segments[-1].text}
    return info


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if not path:
        print("Uso: python -m app.video.infrastructure.subtitle_timing <caminho.srt>")
        sys.exit(1)
    result = verify_srt_file(path)
    print("OK:", result["ok"])
    print("Segmentos:", result.get("total_segments", 0))
    if result.get("errors"):
        print("Erros:", result["errors"])
    if result.get("first"):
        print("Primeira legenda:", result["first"])
    if result.get("last"):
        print("Última legenda:", result["last"])

