"""
Motor de cenas semânticas (Semantic Scene Splitting): frases → duração estimada → B-Roll.
Evita divisão por blocos fixos de tempo ou parágrafos inteiros; sincroniza narração ↔ imagem por sentença.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

# Estética Tubequant (alinhada ao Kit Viral / Guia de Produção)
TUBEQUANT_VISUAL_STYLE = (
    "8k resolution, cinematic lighting, dramatic contrast, photorealistic, dark tech aesthetic"
)

# Defaults (sobrescrevíveis por env ou pelo body de /generate-visual-script)
# Teto mais baixo = menos chamadas LLM, guia mais usável (vídeo típico ~30–45 cortes).
DEFAULT_MAX_SCENES = 48
DEFAULT_MAX_WORKERS = 5
DEFAULT_WPM = 155.0
# Frases por chamada LLM em modo lote (0 = legado: uma chamada por frase em paralelo).
DEFAULT_BATCH_CHUNK = 8

# Compat: imports antigos
MAX_SCENES = DEFAULT_MAX_SCENES


def resolve_max_scenes(override: Optional[int] = None) -> int:
    """VISUAL_SCENE_MAX_SCENES ou override (1–400)."""
    raw = os.getenv("VISUAL_SCENE_MAX_SCENES")
    try:
        base = int(raw) if raw not in (None, "") else DEFAULT_MAX_SCENES
    except ValueError:
        base = DEFAULT_MAX_SCENES
    base = max(1, min(400, base))
    if override is not None:
        return max(1, min(400, override))
    return base


def resolve_max_workers(override: Optional[int] = None) -> int:
    """VISUAL_SCENE_MAX_WORKERS ou override (1–16)."""
    raw = os.getenv("VISUAL_SCENE_MAX_WORKERS")
    try:
        base = int(raw) if raw not in (None, "") else DEFAULT_MAX_WORKERS
    except ValueError:
        base = DEFAULT_MAX_WORKERS
    base = max(1, min(16, base))
    if override is not None:
        return max(1, min(16, override))
    return base


def resolve_wpm(override: Optional[float] = None) -> float:
    """VISUAL_SCENE_WPM ou override (80–300)."""
    raw = os.getenv("VISUAL_SCENE_WPM")
    try:
        base = float(raw) if raw not in (None, "") else DEFAULT_WPM
    except ValueError:
        base = DEFAULT_WPM
    base = max(80.0, min(300.0, base))
    if override is not None:
        return max(80.0, min(300.0, float(override)))
    return base


def resolve_parallel(explicit: Optional[bool] = None) -> bool:
    """VISUAL_SCENE_PARALLEL (default true) se explicit for None."""
    if explicit is not None:
        return explicit
    env = os.getenv("VISUAL_SCENE_PARALLEL", "true").lower().strip()
    return env not in ("0", "false", "no", "off")


def resolve_batch_chunk_size(override: Optional[int] = None) -> int:
    """
    VISUAL_SCENE_BATCH_CHUNK: quantas frases por chamada LLM (1–20). Default 8.
    Use 0 para o modo legado (uma chamada por frase, pool paralelo).
    """
    if override is not None:
        return max(0, min(20, int(override)))
    raw = os.getenv("VISUAL_SCENE_BATCH_CHUNK", str(DEFAULT_BATCH_CHUNK))
    try:
        v = int(raw)
    except ValueError:
        v = DEFAULT_BATCH_CHUNK
    return max(0, min(20, v))
# Duração mínima/máxima por frase (segundos) — chars/15 com teto
MIN_SENTENCE_DURATION_SEC = 2.0
MAX_SENTENCE_DURATION_SEC = 45.0
# Caracteres por segundo de fala (heurística; ~12–15 chars/s em PT-BR)
DEFAULT_CHARS_PER_SECOND = 15.0


def _split_sentences_regex(text: str) -> List[str]:
    """Fallback sem NLTK: quebra em frases por pontuação forte."""
    if not (text := text.strip()):
        return []
    # Normaliza quebras de linha; divide por . ! ? seguido de espaço
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.replace("\r", ""))
    out: List[str] = []
    for p in parts:
        if not (p := p.strip()):
            continue
        # Sub-frases por ; ou : em blocos longos
        if len(p) > 220 and (";" in p or ":" in p):
            sub = re.split(r"(?<=[;:])\s+", p)
            for s in sub:
                if s.strip():
                    out.append(s.strip())
        else:
            out.append(p)
    return out


def split_into_sentences(script_text: str) -> List[str]:
    """
    Quebra o roteiro em frases completas.

    Preferência: NLTK sent_tokenize (punkt). Fallback: regex.
    """
    if not (script_text := (script_text or "").strip()):
        return []
    try:
        import nltk  # type: ignore
        from nltk.tokenize import sent_tokenize

        # Modelo punkt default (inglês) segmenta bem PT na prática para . ? !
        sentences = sent_tokenize(script_text)
        if not sentences:
            return _split_sentences_regex(script_text)
        return [s.strip() for s in sentences if s.strip()]
    except Exception as e:
        logger.debug("NLTK sentence split failed, using regex: %s", e)
        return _split_sentences_regex(script_text)


def merge_short_sentences(sentences: Sequence[str], min_chars: int = 42) -> List[str]:
    """Junta frases muito curtas para não gerar cenas de < 2s com ruído nem explodir chamadas LLM."""
    if not sentences:
        return []
    merged: List[str] = []
    buf = ""
    for s in sentences:
        s = (s or "").strip()
        if not s:
            continue
        if not buf:
            buf = s
            continue
        if len(buf) < min_chars:
            buf = f"{buf} {s}".strip()
        else:
            merged.append(buf)
            buf = s
    if buf:
        merged.append(buf)
    return merged


def estimate_duration_seconds(
    sentence: str,
    *,
    chars_per_second: float = DEFAULT_CHARS_PER_SECOND,
    wpm: Optional[float] = None,
) -> float:
    """
    Estima duração de fala da frase.

    - Modo padrão: len(sentence) / chars_per_second (ex.: /15 ≈ segundos pedidos no spec).
    - Se wpm for passado, usa palavras / (wpm/60) e faz média com o heurístico de chars para suavizar.
    """
    s = (sentence or "").strip()
    if not s:
        return MIN_SENTENCE_DURATION_SEC
    by_chars = len(s) / max(chars_per_second, 1e-6)
    if wpm and wpm > 0:
        words = max(1, len(s.split()))
        by_words = words / (wpm / 60.0)
        dur = 0.55 * by_chars + 0.45 * by_words
    else:
        dur = by_chars
    return max(MIN_SENTENCE_DURATION_SEC, min(MAX_SENTENCE_DURATION_SEC, dur))


def _sentiment_palette_hint(sentence: str) -> str:
    """Dica de paleta (neon) para o prompt — não é classificador ML, só keywords."""
    low = sentence.lower()
    chaos = any(
        w in low
        for w in (
            "debt",
            "dívida",
            "crash",
            "erro",
            "error",
            "bug",
            "chaos",
            "medo",
            "fear",
            "loss",
            "perda",
            "crise",
        )
    )
    order = any(
        w in low
        for w in (
            "order",
            "ordem",
            "wealth",
            "riqueza",
            "success",
            "sucesso",
            "gain",
            "lucro",
            "green",
            "growth",
        )
    )
    wisdom = any(
        w in low
        for w in (
            "mindset",
            "sistema",
            "control",
            "controle",
            "data",
            "strategy",
            "estratégia",
            "blue",
        )
    )
    hints: List[str] = []
    if chaos:
        hints.append("subtle red digital accent lighting (chaos/tension), not dominant")
    if order and not chaos:
        hints.append("subtle emerald green neon accent (prosperity/order)")
    if wisdom:
        hints.append("subtle cool blue neon accent (clarity / control)")
    if not hints:
        hints.append("balanced cool blue and cyan accent lighting")
    return "; ".join(hints)


# Categorias visuais para anti-redundância (keywords em EN/PT)
_VISUAL_CATEGORIES: dict[str, tuple[str, ...]] = {
    "CHAR": (
        "philosopher",
        "man",
        "woman",
        "figure",
        "statue",
        "bust",
        "person",
        "face",
        "human",
        "homem",
        "mulher",
        "pessoa",
        "filósofo",
        "estátua",
    ),
    "ENV": (
        "cityscape",
        "office",
        "landscape",
        "temple",
        "room",
        "city",
        "building",
        "street",
        "escritório",
        "cidade",
        "sala",
        "rua",
        "templo",
    ),
    "MACRO": (
        "coin",
        "eye",
        "gear",
        "clock",
        "hand",
        "chart",
        "moeda",
        "gráfico",
        "relógio",
        "mão",
        "detalhe",
        "close-up",
        "macro",
    ),
    "ABSTRACT": (
        "energy",
        "code",
        "smoke",
        "static",
        "void",
        "particle",
        "matrix",
        "data stream",
        "abstrata",
        "código",
        "energia",
    ),
}


def get_visual_category(prompt_or_text: str) -> str:
    """Classifica texto de cena/prompt para evitar repetição de 'estátua' ou 'neon' toda hora."""
    t = (prompt_or_text or "").lower()
    for cat, keywords in _VISUAL_CATEGORIES.items():
        if any(kw in t for kw in keywords):
            return cat
    return "MISC"


def build_redundancy_instruction_from_history(last_prompts: Sequence[str]) -> str:
    """
    Instrução extra para a LLM com base nas últimas 3 imagens geradas (evita sequências repetitivas).
    """
    if not last_prompts:
        return ""
    cats = [get_visual_category(p) for p in last_prompts[-3:]]
    if cats.count("CHAR") >= 2:
        return (
            "VARIATION: Avoid people, faces, or statues. Focus on MACRO detail, environment, "
            "architecture, or data visualization — still photorealistic."
        )
    if cats.count("ABSTRACT") >= 2:
        return (
            "VARIATION: Avoid abstract voids or pure code backgrounds. Use a concrete, photorealistic "
            "object or environment with strong subject matter."
        )
    if cats.count("ENV") >= 2:
        return (
            "VARIATION: Avoid another wide cityscape/office. Use a tight MACRO shot or a symbolic object "
            "on a desk — change the angle."
        )
    if cats.count("MACRO") >= 2:
        return "VARIATION: Pull back from macro; show a wider ENVIRONMENT or a human-scale scene with context."
    return ""


_MARK_PROMPT = "<<<PROMPT_EN>>>"
_MARK_DESC = "<<<DESC_PT>>>"
# Marcador no user prompt para o endpoint LLM subir max_tokens (lote JSON).
BROLL_BATCH_MARKER = "<<<BROLL_BATCH_JSON>>>"


def parse_broll_llm_response(raw: str) -> Tuple[str, str]:
    """
    Extrai prompt em inglês + descrição da cena em PT do formato com marcadores.
    Se não houver marcadores, devolve o texto inteiro como prompt EN e desc PT vazia.
    """
    text = (raw or "").strip()
    if _MARK_PROMPT in text and _MARK_DESC in text:
        try:
            rest = text.split(_MARK_PROMPT, 1)[1]
            prompt_en, _, desc_rest = rest.partition(_MARK_DESC)
            prompt_en = prompt_en.strip()
            desc_pt = desc_rest.strip()
            if prompt_en:
                return prompt_en, desc_pt
        except Exception:
            pass
    return text, ""


def build_broll_system_prompt() -> str:
    """System prompt (role + diretrizes) para um único B-Roll + nota de cena em PT."""
    return f"""ROLE: You are a B-roll director. The voiceover may be in Portuguese or English.

TASK (two parts):
A) Write ONE English image prompt for AI image generation (Midjourney/DALL-E). It must LITERALLY match what the sentence is about (who/what/where/action). Do not add random "dark tech" clichés (binary code, marble busts, holographic cities) unless the sentence explicitly mentions them.
B) Write ONE short line in PORTUGUESE for the video director: what appears on screen in plain language (plan of scene / focus). Max ~140 characters.

STYLE: End the English prompt with atmosphere: "{TUBEQUANT_VISUAL_STYLE}" — but the SUBJECT must come from the sentence.

ANTI-REPETITION: Vary shot type vs previous scenes when instructed in the user message.

OUTPUT FORMAT — use these exact markers, no markdown:
{_MARK_PROMPT}
<English image prompt, one paragraph>
{_MARK_DESC}
<One line in Portuguese describing the shot for the director>"""


def build_broll_user_prompt(
    sentence: str,
    *,
    redundancy_extra: str = "",
    previous_sentence: Optional[str] = None,
) -> str:
    """User message para um único B-Roll."""
    parts = [
        f"CONTEXTO DA CENA (voiceover):\n{sentence.strip()}",
    ]
    if previous_sentence:
        parts.append(f"FRASE ANTERIOR (só contexto, não ilustrar): {previous_sentence.strip()}")
    pal = _sentiment_palette_hint(sentence)
    parts.append(f"PALETA SUGERIDA: {pal}")
    if redundancy_extra:
        parts.append(redundancy_extra)
    parts.append(
        "Use the required OUTPUT FORMAT with <<<PROMPT_EN>>> and <<<DESC_PT>>> markers. "
        "The Portuguese line must describe only what is seen, aligned with the voiceover."
    )
    return "\n\n".join(parts)


def build_broll_batch_system_prompt() -> str:
    """Instruções para gerar N cenas em um único JSON (melhor coerência e muito menos round-trips)."""
    return f"""ROLE: You are a B-roll director. Each line is one voiceover beat (Portuguese or English).

TASK: For EVERY line, produce one object in a JSON array, IN THE SAME ORDER as the lines.
Each object must have exactly two string fields:
- "prompt_en": ONE English image prompt for Midjourney/DALL-E. The SUBJECT must match that line literally (who/what/where/action). End with this atmosphere (append verbatim): {TUBEQUANT_VISUAL_STYLE}
- "desc_pt": ONE short line in Portuguese for the video director (what appears on screen), max ~140 characters.

RULES:
- Vary shot types across the array: mix wide establishing, medium, macro/detail, environment — do not repeat the same visual formula every line.
- Do not add random clichés (binary rain, marble busts, holographic cities) unless the line mentions them.
- Output ONLY valid JSON: a single array [...]. No markdown fences, no commentary before or after."""


def build_broll_batch_user_chunk(lines: Sequence[str]) -> str:
    """Lista numerada de frases + marcador para max_tokens no servidor."""
    numbered = "\n".join(f"{i + 1}. {s.strip()}" for i, s in enumerate(lines) if (s or "").strip())
    return f"{BROLL_BATCH_MARKER}\nVOICEOVER LINES (generate exactly {len(lines)} objects, same order):\n{numbered}"


def parse_broll_batch_response(raw: str, expected: int) -> List[Tuple[str, str]]:
    """Extrai lista de (prompt_en, desc_pt) do JSON; preenche vazios se o modelo truncar."""
    text = (raw or "").strip()
    if not text:
        return [("", "")] * expected
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    # Alguns modelos prefixam texto; tenta achar o primeiro '['
    lb = text.find("[")
    rb = text.rfind("]")
    if lb != -1 and rb > lb:
        text = text[lb : rb + 1]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("B-roll batch JSON parse failed, length raw=%s", len(raw or ""))
        return [("", "")] * expected
    if not isinstance(data, list):
        return [("", "")] * expected
    out: List[Tuple[str, str]] = []
    for item in data[:expected]:
        if not isinstance(item, dict):
            out.append(("", ""))
            continue
        pe = (
            item.get("prompt_en")
            or item.get("promptEn")
            or item.get("en")
            or ""
        )
        dpt = item.get("desc_pt") or item.get("descPt") or item.get("pt") or ""
        out.append((str(pe).strip(), str(dpt).strip()))
    while len(out) < expected:
        out.append(("", ""))
    return out[:expected]


def generate_broll_prompts_batched(
    sentences: Sequence[str],
    generate_fn: Callable[[str], str],
    *,
    chunk_size: int = 8,
    max_chunk_workers: int = 4,
) -> List[Tuple[str, str]]:
    """
    Gera B-roll em lotes: poucas chamadas LLM com contexto compartilhado (mais rápido, variação explícita no prompt).
    chunk_size: frases por chamada (1–20).
    max_chunk_workers: paralelismo entre lotes (não entre frases do mesmo lote).
    """
    n = len(sentences)
    if n == 0:
        return []
    sents = [(s or "").strip() for s in sentences]
    cs = max(1, min(20, chunk_size))
    chunks: List[List[Tuple[int, str]]] = []
    idx = 0
    while idx < n:
        block_len = min(cs, n - idx)
        block = [(idx + j, sents[idx + j]) for j in range(block_len)]
        chunks.append(block)
        idx += block_len

    def process_chunk(block: List[Tuple[int, str]]) -> Dict[int, Tuple[str, str]]:
        lines = [s for _, s in block]
        sys_p = build_broll_batch_system_prompt()
        user_p = build_broll_batch_user_chunk(lines)
        full = f"{sys_p}\n\n{user_p}"
        raw = (generate_fn(full) or "").strip()
        parsed = parse_broll_batch_response(raw, len(lines))
        out: Dict[int, Tuple[str, str]] = {}
        for local_i, (global_i, sent) in enumerate(block):
            pe, dpt = parsed[local_i] if local_i < len(parsed) else ("", "")
            if not pe or pe == "—":
                pe = _fallback_prompt_en(sent)
            if not (dpt or "").strip():
                dpt = sent[:140] + ("…" if len(sent) > 140 else "")
            out[global_i] = (pe, dpt)
        return out

    merged: Dict[int, Tuple[str, str]] = {}
    if len(chunks) == 1:
        merged.update(process_chunk(chunks[0]))
    else:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        workers = max(1, min(max_chunk_workers, len(chunks), 8))
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = list(ex.submit(process_chunk, ch) for ch in chunks)
            for fut in as_completed(futs):
                merged.update(fut.result())
    pairs: List[Tuple[str, str]] = []
    for i in range(n):
        sent = sents[i] or "—"
        pairs.append(
            merged.get(
                i,
                (_fallback_prompt_en(sent), (sent[:140] + ("…" if len(sent) > 140 else "")) if sent != "—" else ""),
            )
        )
    return pairs


@dataclass
class DynamicScene:
    start_sec: float
    end_sec: float
    narration: str
    duration_sec: float


def build_dynamic_scenes_from_sentences(
    sentences: Sequence[str],
    *,
    chars_per_second: float = DEFAULT_CHARS_PER_SECOND,
    wpm: Optional[float] = 155.0,
) -> List[DynamicScene]:
    """Monta timeline a partir de uma lista de frases já preparada."""
    scenes: List[DynamicScene] = []
    t = 0.0
    for sent in sentences:
        if not (sent := (sent or "").strip()):
            continue
        d = estimate_duration_seconds(sent, chars_per_second=chars_per_second, wpm=wpm)
        scenes.append(
            DynamicScene(
                start_sec=t,
                end_sec=t + d,
                narration=sent,
                duration_sec=d,
            )
        )
        t += d
    return scenes


def build_dynamic_scenes(
    script_text: str,
    *,
    chars_per_second: float = DEFAULT_CHARS_PER_SECOND,
    wpm: Optional[float] = 155.0,
    max_scenes: Optional[int] = None,
) -> List[DynamicScene]:
    """
    Monta timeline por frase: start/end em segundos e narração = frase completa.
    """
    sentences = split_into_sentences(script_text)
    sentences = merge_short_sentences(sentences)
    cap = resolve_max_scenes(max_scenes)
    if len(sentences) > cap:
        logger.warning("Truncating scenes from %s to %s", len(sentences), cap)
        sentences = sentences[:cap]

    return build_dynamic_scenes_from_sentences(
        sentences,
        chars_per_second=chars_per_second,
        wpm=wpm,
    )


def format_mmss_range(start_sec: float, end_sec: float) -> str:
    """Formato 'M:SS - M:SS' (ex.: 0:00 - 0:05) para UI e PDF."""

    def fmt(x: float) -> str:
        m = int(x // 60)
        s = int(round(x % 60))
        if s >= 60:
            m += 1
            s = 0
        return f"{m}:{s:02d}"

    return f"{fmt(start_sec)} - {fmt(end_sec)}"


def _fallback_prompt_en(sent: str) -> str:
    return (
        f"{TUBEQUANT_VISUAL_STYLE}, cinematic wide shot illustrating the idea: "
        f"{sent[:120]}..."
    )


def generate_broll_prompts_sequential(
    sentences: Sequence[str],
    generate_fn: Callable[[str], str],
    *,
    use_redundancy: bool = True,
) -> List[Tuple[str, str]]:
    """
    Gera (prompt_en, desc_pt) por frase em ordem. use_redundancy usa últimos 3 prompts EN.
    """
    prompts_en: List[str] = []
    pairs: List[Tuple[str, str]] = []
    for i, sent in enumerate(sentences):
        extra = ""
        if use_redundancy and prompts_en:
            extra = build_redundancy_instruction_from_history(prompts_en)
        prev = sentences[i - 1] if i > 0 else None
        user = build_broll_user_prompt(sent, redundancy_extra=extra, previous_sentence=prev)
        full_prompt = f"{build_broll_system_prompt()}\n\n{user}"
        raw = (generate_fn(full_prompt) or "").strip()
        pe, dpt = parse_broll_llm_response(raw)
        if not pe or pe == "—":
            pe = _fallback_prompt_en(sent)
            dpt = dpt or (sent[:140] + ("…" if len(sent) > 140 else ""))
        if not (dpt or "").strip():
            dpt = "Plano visual alinhado ao trecho narrado (imagem fiel à fala desta linha)."
        prompts_en.append(pe)
        pairs.append((pe, dpt))
    return pairs


def generate_broll_prompts_parallel(
    sentences: Sequence[str],
    generate_fn: Callable[[str], str],
    *,
    max_workers: int = 5,
) -> List[Tuple[str, str]]:
    """
    Gera (prompt_en, desc_pt) em paralelo. Redundância baseada nas frases anteriores (texto).
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    n = len(sentences)
    if n == 0:
        return []

    def instruction_for_index(idx: int) -> str:
        prior = [sentences[j] for j in range(max(0, idx - 3), idx)]
        if not prior:
            return ""
        pseudo_prompts = prior
        return build_redundancy_instruction_from_history(pseudo_prompts)

    def one(idx: int) -> tuple[int, Tuple[str, str]]:
        sent = sentences[idx]
        extra = instruction_for_index(idx)
        prev = sentences[idx - 1] if idx > 0 else None
        user = build_broll_user_prompt(sent, redundancy_extra=extra, previous_sentence=prev)
        full_prompt = f"{build_broll_system_prompt()}\n\n{user}"
        raw = (generate_fn(full_prompt) or "").strip()
        pe, dpt = parse_broll_llm_response(raw)
        if not pe or pe == "—":
            pe = (
                f"{TUBEQUANT_VISUAL_STYLE}, cinematic shot illustrating: {sent[:120]}..."
            )
            dpt = dpt or (sent[:140] + ("…" if len(sent) > 140 else ""))
        if not (dpt or "").strip():
            dpt = "Plano visual alinhado ao trecho narrado (imagem fiel à fala desta linha)."
        return idx, (pe, dpt)

    results: List[Optional[Tuple[str, str]]] = [None] * n
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(one, i): i for i in range(n)}
        for fut in as_completed(futs):
            idx, pair = fut.result()
            results[idx] = pair
    out: List[Tuple[str, str]] = []
    for r in results:
        out.append(r if r is not None else ("", ""))
    return out
