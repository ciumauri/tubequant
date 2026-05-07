"""
Idioma (roteiro) e rótulos de UI para o tipo de ideia; sem geração heurística de cenas/thumbs.
"""

from __future__ import annotations

import re
from typing import Literal

ThumbnailLang = Literal["en", "pt", "es", "fr", "hi", "ur", "ja", "zh", "ko"]

# Idiomas em que overlay/gancho devem usar apenas caracteres latinos (Hinglish, romaji, pinyin, etc.).
ROMANIZED_THUMBNAIL_LANGS: frozenset[str] = frozenset({"hi", "ur", "ja", "zh", "ko"})

# Mesmo padrão de scripts proibidos que em `app.api.llm` (roteiros / overlay).
FORBIDDEN_NON_LATIN_IN_THUMB_TEXT_RE = re.compile(
    r"[\u0900-\u097F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF"
    r"\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]"
)

_LANG_ALIASES: dict[str, ThumbnailLang] = {
    "en": "en",
    "english": "en",
    "pt": "pt",
    "pt-br": "pt",
    "pt_br": "pt",
    "ptbr": "pt",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "es": "es",
    "es-es": "es",
    "es-mx": "es",
    "es_es": "es",
    "spanish": "es",
    "espanol": "es",
    "español": "es",
    "espanhol": "es",
    "fr": "fr",
    "fr-fr": "fr",
    "fr_fr": "fr",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
    "hi": "hi",
    "hin": "hi",
    "hinglish": "hi",
    "hindi": "hi",
    "hi-in": "hi",
    "hi_in": "hi",
    "ur": "ur",
    "urd": "ur",
    "urdu": "ur",
    "ur-pk": "ur",
    "ur_pk": "ur",
    "ja": "ja",
    "jp": "ja",
    "jpn": "ja",
    "japanese": "ja",
    "ja-jp": "ja",
    "zh": "zh",
    "zho": "zh",
    "chinese": "zh",
    "cmn": "zh",
    "zh-cn": "zh",
    "zh_cn": "zh",
    "zh-tw": "zh",
    "ko": "ko",
    "kor": "ko",
    "korean": "ko",
    "ko-kr": "ko",
    "ko_kr": "ko",
}


def guess_lang_from_text(text: str) -> ThumbnailLang:
    if not text or len(text.strip()) < 8:
        return "en"
    sample = text[:4000]
    sample_lower = sample.lower()
    if re.search(r"[\u0900-\u097F]", sample):
        return "hi"
    if re.search(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]", sample):
        return "ur"
    if re.search(r"[\u3040-\u309F\u30A0-\u30FF]", sample):
        return "ja"
    if re.search(r"[\uAC00-\uD7AF]", sample):
        return "ko"
    if re.search(r"[\u3400-\u4DBF\u4E00-\u9FFF]", sample):
        return "zh"
    hinglish_re = re.compile(
        r"\b(aap|apne|aur|bharat|bhi|desh|din|ek|gaya|gayi|gayi|gupt|hai|hain|"
        r"hum|jab|kar|ke|ki|ko|kya|kyun|kyu|lekin|liye|log|magar|main|maine|"
        r"mein|nahi|nahin|ne|par|pehle|raat|raaton|sabhyata|sabhyataen|se|tab|"
        r"woh|yeh|ye)\b",
        re.IGNORECASE,
    )
    if hinglish_re.search(sample):
        return "hi"
    if "ção" in sample_lower or "ções" in sample_lower:
        return "pt"
    if "ação" in sample_lower:
        return "pt"
    if any(c in text for c in "ãõ"):
        return "pt"
    if "ç" in text:
        return "pt"
    if any(c in text for c in "ñ¿¡"):
        return "es"
    # Francês (heurística leve: acentos + palavras muito comuns)
    if any(c in text for c in "éèêëàâîïôùûüœ"):
        return "fr"

    pt_re = re.compile(
        r"\b(não|você|verdade|ninguém|também|está|estão|porque|muito|isso|são|"
        r"há|já|mesmo|nesse|nessa|pelo|pela|então|sobre|entre|após|"
        r"quando|onde|como|quem|qual|qualquer)\b",
        re.IGNORECASE,
    )
    es_re = re.compile(
        r"\b(qué|cómo|también|usted|porque|muy|verdad|español|cuándo|número|años)\b",
        re.IGNORECASE,
    )
    fr_re = re.compile(
        r"\b(le|la|les|des|une|un|vous|est|pas|comme|pour|avec|mais|dans|sur)\b",
        re.IGNORECASE,
    )
    if pt_re.search(sample):
        return "pt"
    if es_re.search(sample):
        return "es"
    if fr_re.search(sample):
        return "fr"

    pt_markers = (
        "ção ",
        "ções ",
        " não ",
        " você ",
        "você",
        " ninguém ",
        " também ",
        " está ",
        " foi ",
        " como ",
        " para ",
        " muito ",
        " há ",
        " já ",
        " seus ",
        " suas ",
    )
    es_markers = (
        "ación ",
        "ciónes ",
        " qué ",
        " cómo ",
        " también ",
        " está ",
        " para ",
        " muy ",
        " más ",
        " número ",
        " años ",
        "¿",
    )
    pt_score = sum(1 for m in pt_markers if m in sample_lower)
    es_score = sum(1 for m in es_markers if m in sample_lower)
    if pt_score >= 2 and pt_score >= es_score:
        return "pt"
    if es_score >= 2:
        return "es"
    return "en"


def normalize_thumbnail_lang(language: str | None, script_hint: str | None = None) -> ThumbnailLang:
    raw = (language or "").strip().lower().replace(" ", "")
    if raw:
        if raw.startswith("pt"):
            return "pt"
        if raw.startswith("es"):
            return "es"
        if raw.startswith("fr"):
            return "fr"
        if raw.startswith("en"):
            return "en"
        if raw.startswith("hi"):
            return "hi"
        if raw.startswith("ur"):
            return "ur"
        if raw.startswith("ja"):
            return "ja"
        if raw.startswith("zh"):
            return "zh"
        if raw.startswith("ko"):
            return "ko"
        resolved = _LANG_ALIASES.get(raw)
        if resolved:
            return resolved
    return guess_lang_from_text(script_hint or "")


_EMOTION_LABELS: dict[ThumbnailLang, dict[str, str]] = {
    "en": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
    "pt": {
        "shock": "Impacto",
        "discovery": "Descoberta",
        "curiosity": "Curiosidade",
        "authority": "Autoridade",
    },
    "es": {
        "shock": "Impacto",
        "discovery": "Descubrimiento",
        "curiosity": "Curiosidad",
        "authority": "Autoridad",
    },
    "fr": {
        "shock": "Choc",
        "discovery": "Découverte",
        "curiosity": "Curiosité",
        "authority": "Autorité",
    },
    "hi": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
    "ur": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
    "ja": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
    "zh": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
    "ko": {
        "shock": "Shock",
        "discovery": "Discovery",
        "curiosity": "Curiosity",
        "authority": "Authority",
    },
}

_ARCHETYPE_LABELS: dict[ThumbnailLang, dict[str, str]] = {
    "en": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
    "pt": {
        "explosion": "Explosão",
        "transformation": "Transformação",
        "curiosity": "Curiosidade",
        "power": "Poder",
        "shock": "Impacto",
    },
    "es": {
        "explosion": "Explosión",
        "transformation": "Transformación",
        "curiosity": "Curiosidad",
        "power": "Poder",
        "shock": "Impacto",
    },
    "fr": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosité",
        "power": "Pouvoir",
        "shock": "Choc",
    },
    "hi": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
    "ur": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
    "ja": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
    "zh": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
    "ko": {
        "explosion": "Explosion",
        "transformation": "Transformation",
        "curiosity": "Curiosity",
        "power": "Power",
        "shock": "Shock",
    },
}


def emotion_label_for_lang(emotion_key: str, lang: ThumbnailLang) -> str:
    if not emotion_key:
        return ""
    k = emotion_key.strip().lower()
    return _EMOTION_LABELS.get(lang, _EMOTION_LABELS["en"]).get(k, emotion_key.capitalize())


def archetype_label_for_lang(archetype_key: str, lang: ThumbnailLang) -> str:
    if not archetype_key:
        return ""
    k = archetype_key.strip().lower()
    return _ARCHETYPE_LABELS.get(lang, _ARCHETYPE_LABELS["en"]).get(
        k, archetype_key.capitalize()
    )
