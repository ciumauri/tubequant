"""
Ideias de thumbnail via LLM (BYOK), ancoradas no roteiro — sem bancos fixos por tópico.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable, Dict, List, Optional

from app.services.hybrid_llm_service import AllLLMProvidersFailedError, HybridLLMService
from app.services.image_service import _sanitize_overlay_text
from app.thumbnail.domain.prompt_builder import build_prompt
from app.thumbnail.domain.thumbnail_i18n import (
    FORBIDDEN_NON_LATIN_IN_THUMB_TEXT_RE,
    ROMANIZED_THUMBNAIL_LANGS,
    ThumbnailLang,
    archetype_label_for_lang,
    emotion_label_for_lang,
)
from app.thumbnail.domain.thumbnail_types import ARCHETYPE_EMOTION

logger = logging.getLogger(__name__)

_MAX_SCRIPT_CHARS = 100_000

THUMBNAIL_IDEAS_SYSTEM = """You are a YouTube thumbnail creative. You only see the title, optional channel niche, and full script in the user message. Every idea you output must be justified by that material alone (same video, same subject, same through-line as the script). Do not invent a different topic.

Output only valid JSON, no markdown fences, no extra commentary.

For each of the N requested items (N is given in the user message):
- "text_overlay": 2–4 very short words (punchy hook), max ~28 characters; one line when possible, same language as the script. No colons, no subordinate clauses: avoid long phrases.
- "visual_hook": one sentence: a still frame a designer could shoot or generate; do not include readable on-screen text in this description. Same language as the script when the script is not in English; English is fine when the script is in English.
- "thumbnail_type": one of: curiosity, shock, power, transformation, explosion (lowercase ASCII).
- "emotion": one or two words, same language as the overlay.
- "ctr_score": a number from 1 to 10 (your quick estimate of click appeal for this specific script).

Top-level JSON must be: {"thumbnails": [ { ... } ]} with array length exactly N."""

_ROMANIZATION_BY_LANG: dict[str, str] = {
    "hi": (
        "Audience: HINGLISH — romanized Hindi for Indian YouTube. "
        "For text_overlay, emotion, and visual_hook use ONLY Latin letters (A–Z), digits, and basic punctuation. "
        "Never Devanagari. Mirror the register of the title/script: mix Hindi roots with natural English "
        '(e.g. "Raat bhar gayab", "Bharat ki gupt sabhyata", "Kaun tha asli raaz"). '
        "Do NOT use all-English-only slogans that ignore the Hindi channel voice (e.g. avoid overlay sets where every line is only generic English like VANISHED OVERNIGHT)."
    ),
    "ur": (
        "Audience: Romanized Urdu (Latin letters only). No Arabic script. "
        "Blend Urdu and English as typical Urdu YouTube thumbnails in PK/IN."
    ),
    "ja": (
        "Audience: Japanese content but ALL user-facing phrase fields in Romaji (Latin letters only). "
        "No Hiragana, Katakana, or Kanji in text_overlay, emotion, or visual_hook."
    ),
    "zh": (
        "Audience: Chinese content but text_overlay, emotion, and visual_hook in Pinyin (with tone marks optional) "
        "using Latin letters only. No Han characters."
    ),
    "ko": (
        "Audience: Korean content but text_overlay, emotion, and visual_hook in romanized Korean (Revised Romanization), "
        "Latin letters only. No Hangul."
    ),
}

_LATIN_WORD_RE = re.compile(r"[A-Za-z]+")


def _romanization_addon(lang: ThumbnailLang) -> str:
    if lang not in ROMANIZED_THUMBNAIL_LANGS:
        return ""
    body = _ROMANIZATION_BY_LANG.get(lang, _ROMANIZATION_BY_LANG["hi"])
    return (
        "\n\nROMANIZATION (mandatory for this request):\n"
        f"{body}\n"
        "thumbnail_type must remain one of the allowed lowercase English keys in JSON (curiosity, shock, etc.); "
        "only human-facing strings (text_overlay, emotion, visual_hook) follow the audience script rules above."
    )


def _items_contain_forbidden_scripts(items: list[dict[str, Any]]) -> bool:
    for it in items:
        for key in ("text_overlay", "overlay", "emotion", "visual_hook"):
            val = it.get(key)
            if isinstance(val, str) and FORBIDDEN_NON_LATIN_IN_THUMB_TEXT_RE.search(val):
                return True
    return False


# Palavras curtas típicas de Hinglish; se nenhuma aparece e o overlay é só ASCII "marketing", pedimos retry.
_HINGLISH_LEXEME_RE = re.compile(
    r"\b(aap|apne|aur|bharat|bhi|desh|ek|gayab|gupt|hai|hain|hum|jab|"
    r"ka|kab|kahan|kya|kyun|kyu|lekin|liye|log|magar|main|mein|nahi|nahin|"
    r"ne|par|raat|raaz|sabhyata|sach|woh|yeh|ye|kaun|kis|kisne|kyun|tab)\b",
    re.IGNORECASE,
)


def _overlay_lacks_hinglish_voice(overlay: str) -> bool:
    o = (overlay or "").strip()
    if len(o) < 6:
        return False
    if FORBIDDEN_NON_LATIN_IN_THUMB_TEXT_RE.search(o):
        return False
    words = _LATIN_WORD_RE.findall(o)
    if len(words) < 2:
        return False
    if _HINGLISH_LEXEME_RE.search(o):
        return False
    return True


def _hi_overlays_too_english(items: list[dict[str, Any]]) -> bool:
    for it in items:
        raw = (it.get("text_overlay") or it.get("overlay") or "").strip()
        if _overlay_lacks_hinglish_voice(raw):
            return True
    return False


def _needs_romanization_retry(lang: ThumbnailLang, items: list[dict[str, Any]]) -> bool:
    if lang not in ROMANIZED_THUMBNAIL_LANGS:
        return False
    if _items_contain_forbidden_scripts(items):
        return True
    if lang == "hi" and _hi_overlays_too_english(items):
        return True
    return False


_RETRY_USER_SUFFIX = (
    "\n\nREGENERATE ENTIRE JSON: Last output broke rules. "
    "Fix text_overlay and emotion (and visual_hook) to match ROMANIZATION block — Latin script only where required, "
    "and for Hinglish include Hindi flavor matching the title/script, not only English."
)


def _unwrap_json_block(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, count=1, flags=re.IGNORECASE)
        t = re.sub(r"\s*```\s*$", "", t, count=1)
    return t.strip()


def _parse_thumbnails_json(raw: str) -> list[dict[str, Any]]:
    t = _unwrap_json_block(raw)
    if not t:
        return []
    data = json.loads(t)
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("thumbnails", "ideas", "items", "scenes"):
            v = data.get(key)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


_ARCH_KEYS = frozenset({"curiosity", "shock", "power", "transformation", "explosion"})


def _normalize_type(s: str) -> str:
    k = (s or "").strip().lower()
    return k if k in _ARCH_KEYS else "curiosity"


def _build_accept_factory(expected: int) -> Callable[[Dict[str, Any]], bool]:
    def accept(cand: Dict[str, Any]) -> bool:
        body = (cand.get("content") or "").strip()
        if not body:
            return False
        try:
            items = _parse_thumbnails_json(body)
        except json.JSONDecodeError:
            return False
        if len(items) != expected:
            return False
        for it in items:
            vh = (it.get("visual_hook") or "").strip()
            raw_ov = (it.get("text_overlay") or it.get("overlay") or "").strip()
            ov = _sanitize_overlay_text(raw_ov, max_chars=32, max_words=4)
            if len(vh) < 8 or len(ov) < 2 or len(ov) > 36:
                return False
        return True

    return accept


def generate_thumbnail_ideas_with_llm(
    llm: HybridLLMService,
    user_id: str,
    *,
    script: str,
    video_title: str,
    niche: Optional[str],
    lang: ThumbnailLang,
    count: int,
) -> list[dict]:
    """
    Gera exatamente `count` ideias; falha com AllLLMProvidersFailedError se ninguém entregar JSON válido.
    """
    script = (script or "").strip()[:_MAX_SCRIPT_CHARS]
    if not script:
        script = (video_title or "").strip() or ""

    lang_name = {
        "pt": "Brazilian Portuguese (pt-BR)",
        "es": "Spanish",
        "en": "English",
        "fr": "French (fr-FR)",
        "hi": "Hinglish — romanized Hindi (Latin letters) matching the script/title; not Devanagari, not English-only overlays",
        "ur": "Romanized Urdu (Latin letters); not Arabic script",
        "ja": "Japanese topic; Romaji (Latin) for overlay/emotion/visual_hook text fields",
        "zh": "Chinese topic; Pinyin (Latin) for overlay/emotion/visual_hook text fields",
        "ko": "Korean topic; romanized Korean (Latin) for overlay/emotion/visual_hook text fields",
    }.get(lang, "the same language as the script and title")

    user_prompt = f"""VIDEO_TITLE:
{video_title or "(no title)"}

NICHE (channel context, may be empty):
{niche or "—"}

AUDIENCE_LANGUAGE for overlays and visual_hook:
{lang_name}

SCRIPT (full; base every idea on this text):
---
{script}
---

Produce exactly {count} items in the JSON format from the system message, using only the title, niche, and script above."""

    count = min(20, max(1, int(count)))
    max_tokens = min(8192, 1200 + count * 450)
    accept = _build_accept_factory(count)
    system_prompt = f"{THUMBNAIL_IDEAS_SYSTEM}{_romanization_addon(lang)}"

    try:
        result = llm.generate_content(
            user_id=user_id,
            prompt=f"{system_prompt}\n\n{user_prompt}",
            request_type="thumbnail_ideas_generation",
            max_tokens=max_tokens,
            temperature=0.45,
            accept_llm_result=accept,
        )
        raw = (result.get("content") or "").strip()
        try:
            items = _parse_thumbnails_json(raw)
        except json.JSONDecodeError as e:
            logger.warning("thumbnail ideas: JSON parse after accept: %s", e)
            raise AllLLMProvidersFailedError(
                "A LLM devolveu uma resposta inválida após o filtro (erro inesperado de parse). Tente de novo.",
                original=e,
                configs_tried=1,
            ) from e
        if len(items) != count:
            raise AllLLMProvidersFailedError(
                f"Número de ideias inválido após geração (esperado {count}, obtido {len(items)}). Tente de novo.",
                original=ValueError("thumbnail_ideas_count"),
                configs_tried=1,
            )
        if _needs_romanization_retry(lang, items):
            logger.info("thumbnail ideas: romanization retry (lang=%s)", lang)
            result = llm.generate_content(
                user_id=user_id,
                prompt=f"{system_prompt}\n\n{user_prompt}{_RETRY_USER_SUFFIX}",
                request_type="thumbnail_ideas_generation",
                max_tokens=max_tokens,
                temperature=0.25,
                accept_llm_result=accept,
            )
            raw = (result.get("content") or "").strip()
            try:
                items = _parse_thumbnails_json(raw)
            except json.JSONDecodeError as e:
                logger.warning("thumbnail ideas: JSON parse after retry: %s", e)
                raise AllLLMProvidersFailedError(
                    "A LLM devolveu uma resposta inválida após o filtro (erro inesperado de parse). Tente de novo.",
                    original=e,
                    configs_tried=1,
                ) from e
            if len(items) != count:
                raise AllLLMProvidersFailedError(
                    f"Número de ideias inválido após geração (esperado {count}, obtido {len(items)}). Tente de novo.",
                    original=ValueError("thumbnail_ideas_count"),
                    configs_tried=1,
                )
    except AllLLMProvidersFailedError:
        raise

    out: list[dict] = []
    for it in items[:count]:
        arch = _normalize_type(str(it.get("thumbnail_type", "")))
        em_key = ARCHETYPE_EMOTION.get(arch, "curiosity")
        try:
            ctr = float(it.get("ctr_score", 7))
        except (TypeError, ValueError):
            ctr = 7.0
        ctr = max(1.0, min(10.0, ctr))
        vh = (it.get("visual_hook") or "").strip() or "—"
        raw_to = (it.get("text_overlay") or it.get("overlay") or "").strip()
        to = _sanitize_overlay_text(raw_to, max_chars=32, max_words=4) if raw_to else "—"
        em = (it.get("emotion") or "").strip() or emotion_label_for_lang(em_key, lang)
        out.append(
            {
                "video_title": video_title,
                "visual_hook": vh,
                "image_prompt": build_prompt(vh, lang=lang),
                "text_overlay": to,
                "thumbnail_type": archetype_label_for_lang(arch, lang),
                "emotion": em,
                "ctr_score": float(ctr),
            }
        )
    return out
