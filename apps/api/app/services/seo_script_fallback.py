"""
Fallback determinístico para extração SEO quando o LLM falha ou o JSON é inválido.

Objetivo: devolver um SeoKit válido (sem 500) com keyword/tags/capítulos derivados do roteiro.
Capítulos: distribuição temporal uniforme por blocos de texto (sem LLM).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import List

from app.core.entities.seo_kit import SeoKit
from app.services.seo_chapters_normalize import (
    estimate_duration_seconds_from_script,
    format_seconds_for_youtube_chapter,
    normalize_chapters_for_video_duration,
)

# Stopwords mínimas (pt/en/es) — lista curta para não inflar dependências (sem NLTK).
_STOPWORDS = frozenset(
    x.strip().lower()
    for x in """
    a o os as um uma uns umas de do da dos das em no na nos nas por para com sem sob
    el la los las lo les un una uno une le les du des au aux et en dans sur par pour
    avec sans chez comme mais ou où qui que quoi dont dont
    the a an and or but if in on at to for of is it as be by we you are was were
    this that these those from with into onto than then them their there they
    not no yes so too very just also about over out up down can could should would
    will may might must shall its our your my her his their what when which who how
    all any both each few more most other some such same own such only even ever
    just like well back after before again here why way two one first new
    """.split()
)


def _strip_inline_timecodes(text: str) -> str:
    """Remove prefixos tipo 0:00-0:15 ou 1:30 no início de linhas (batidas PicoClaw)."""
    lines = []
    for line in (text or "").splitlines():
        s = re.sub(
            r"^\s*\d{1,2}:\d{2}(?:\.\d+)?\s*-\s*\d{1,2}:\d{2}(?:\.\d+)?\s*",
            "",
            line.strip(),
        )
        if s:
            lines.append(s)
    return "\n".join(lines)


def _tokens(text: str) -> List[str]:
    raw = _strip_inline_timecodes(text)
    return re.findall(r"[a-zA-Zà-ÿÀ-Ÿ0-9]+", raw.lower())


def _bigram_scores(tokens: List[str]) -> Counter:
    """Conta bigramas consecutivos (palavra, palavra) excluindo stopwords curtas."""
    c: Counter = Counter()
    for i in range(len(tokens) - 1):
        a, b = tokens[i], tokens[i + 1]
        if len(a) < 3 or len(b) < 3:
            continue
        if a in _STOPWORDS or b in _STOPWORDS:
            continue
        c[(a, b)] += 1
    return c


def _unigram_scores(tokens: List[str]) -> Counter:
    c: Counter = Counter()
    for w in tokens:
        if len(w) < 4 or w in _STOPWORDS:
            continue
        c[w] += 1
    return c


def _pick_primary_keyword(text: str) -> str:
    tokens = _tokens(text)
    if not tokens:
        return "video content"

    bi = _bigram_scores(tokens)
    if bi:
        (pair, _) = bi.most_common(1)[0]
        return f"{pair[0]} {pair[1]}"

    uni = _unigram_scores(tokens)
    if uni:
        (w, _) = uni.most_common(1)[0]
        return w

    # Último recurso: primeiras palavras significativas
    head = " ".join(tokens[:5]) if tokens else "video content"
    return (head[:80] + ("…" if len(head) > 80 else "")).strip() or "video content"


def _tags_csv(text: str, primary: str, max_tags: int = 18) -> str:
    tokens = _tokens(text)
    uni = _unigram_scores(tokens)
    bi = _bigram_scores(tokens)

    ordered: List[str] = []
    seen = set()

    def add(tag: str) -> None:
        t = tag.strip().lower()
        if len(t) < 3 or t in seen:
            return
        seen.add(t)
        ordered.append(tag.strip())

    # Bigramas mais frequentes primeiro (como tags compostas)
    for (a, b), _ in bi.most_common(8):
        add(f"{a} {b}")

    pk = primary.lower()
    if pk and pk not in seen:
        add(primary)

    for w, _ in uni.most_common(40):
        add(w)
        if len(ordered) >= max_tags:
            break

    if not ordered:
        return "youtube, video, content, guide, tips, channel, growth"

    return ", ".join(ordered[:max_tags])


def _split_blocks(text: str, min_blocks: int = 4, max_blocks: int = 12) -> List[str]:
    cleaned = _strip_inline_timecodes(text)
    parts = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
    if len(parts) >= min_blocks:
        return parts[:max_blocks]

    # Parágrafos longos: partir por frases
    flat = re.sub(r"\s+", " ", cleaned).strip()
    sentences = re.split(r"(?<=[.!?])\s+", flat)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    if not sentences:
        return [flat[:120] if flat else "Introduction"]

    blocks: List[str] = []
    buf = ""
    for s in sentences:
        if len(buf) + len(s) < 400:
            buf = (buf + " " + s).strip()
        else:
            if buf:
                blocks.append(buf)
            buf = s
    if buf:
        blocks.append(buf)

    if len(blocks) < min_blocks and flat:
        chunk = max(200, len(flat) // min_blocks)
        blocks = [
            flat[i : i + chunk].strip()
            for i in range(0, len(flat), chunk)
            if flat[i : i + chunk].strip()
        ]

    return blocks[:max_blocks] if blocks else ["Introduction", "Main content", "Conclusion"]


def _title_from_block(block: str, max_len: int = 52) -> str:
    one_line = re.sub(r"\s+", " ", block).strip()
    if len(one_line) <= max_len:
        return one_line or "Section"
    cut = one_line[: max_len - 1].rsplit(" ", 1)[0]
    return (cut or one_line[:max_len]).strip() + "…"


def _chapters_from_script(text: str, max_seconds: float) -> str:
    cap = max(30.0, float(max_seconds))
    blocks = _split_blocks(text)
    n = len(blocks)
    if n == 1:
        lines = [
            (0, "Intro"),
            (int(cap * 0.33), "Main"),
            (int(cap * 0.66), "Outro"),
        ]
    else:
        lines = []
        for i in range(n):
            tsec = int(round((i / max(n - 1, 1)) * cap)) if n > 1 else 0
            lines.append((tsec, _title_from_block(blocks[i])))

    raw = "\n".join(f"{format_seconds_for_youtube_chapter(float(s))} {title}" for s, title in lines)
    return normalize_chapters_for_video_duration(raw, cap)


def _fallback_titles(keyword: str) -> List[str]:
    k = keyword.strip() or "this topic"
    return [
        f"The SHOCKING Truth About {k}",
        f"5 {k} Secrets You Need to Know",
        f"How to Master {k} (Complete Guide)",
    ]


def _fallback_hashtags(keyword: str) -> List[str]:
    k = (keyword or "topic").replace(" ", "").replace("-", "")
    if not k:
        k = "video"
    return [f"#{k}", f"#{k}tips", f"#{k}guide"]


def _wealth_description(keyword: str) -> str:
    k = keyword.strip() or "this topic"
    return (
        f"In this video, you'll learn:\n"
        f"• How to master {k}\n"
        f"• Key strategies for success\n"
        f"• Common mistakes to avoid\n"
        f"• Practical takeaways you can use today\n\n"
        f"This guide summarizes the main ideas from the script so you can publish faster.\n\n"
        f"Comment below what you found most helpful and subscribe for more content like this!"
    )


def build_script_fallback_seo_kit(
    script_text: str,
    video_duration_seconds: float | None = None,
) -> SeoKit:
    """
    Constrói um SeoKit completo só a partir do texto (sem LLM).
    """
    text = (script_text or "").strip()
    primary = _pick_primary_keyword(text)
    tags = _tags_csv(text, primary)

    if video_duration_seconds is not None and video_duration_seconds > 0:
        eff = float(video_duration_seconds)
    else:
        eff = estimate_duration_seconds_from_script(text)

    chapters = _chapters_from_script(text, eff)

    return SeoKit(
        primary_keyword=primary[:200],
        viral_titles=_fallback_titles(primary),
        youtube_description=_wealth_description(primary),
        tags=tags,
        chapters=chapters,
        hashtags=_fallback_hashtags(primary),
        extraction_source="script_fallback",
    )
