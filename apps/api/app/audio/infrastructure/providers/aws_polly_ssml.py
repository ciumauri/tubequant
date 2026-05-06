"""
SSML para AWS Polly: pausas explícitas após pontuação (melhor ritmo em PT-BR que texto plano).

O motor neural do Polly usa pausas curtas na pontuação simples; SSML `<break>` deixa
frases e vírgulas mais naturais. Ver também: roteiro sem `.` entre frases cola tudo numa só respiração.

Refs: https://docs.aws.amazon.com/polly/latest/dg/supportedtags.html
"""
from __future__ import annotations

import re
from typing import Any, Dict
from xml.sax.saxutils import escape


def _speech_rate_percent(settings: Dict[str, Any]) -> str:
    r = settings.get("speech_rate") or settings.get("speech_rate_percent")
    if r is None:
        return "98%"
    if isinstance(r, (int, float)):
        return f"{int(r)}%"
    s = str(r).strip()
    return s if s.endswith("%") else f"{s}%"


def plain_text_to_ssml(text: str, settings: Dict[str, Any]) -> str:
    """
    Converte texto plano em SSML `<speak>` com pausas após sentenças e vírgulas.

    Opções em `settings` (voice_settings / config de áudio):
    - speech_rate / speech_rate_percent: ex. 95 ou "95%" (default 98% — levemente mais calmo)
    - sentence_pause_ms: pausa após . ! ? (default 450)
    - semicolon_pause_ms: após ; (default 320; 0 desliga)
    - comma_pause_ms: após vírgula + espaço (default 200; 0 desliga — vírgulas em decimais são ignoradas)
    - paragraph_pause_ms: substitui quebras de parágrafo (default 550)
    """
    raw = (text or "").strip()
    if not raw:
        return "<speak></speak>"

    sentence_ms = int(settings.get("sentence_pause_ms") or 450)
    semi_ms = int(settings.get("semicolon_pause_ms") or 320)
    comma_ms = int(settings.get("comma_pause_ms") or 200)
    para_ms = int(settings.get("paragraph_pause_ms") or 550)

    # Normaliza quebras de linha antes do escape
    t = raw.replace("\r\n", "\n")
    t = re.sub(r"\n{3,}", "\n\n", t)

    t = escape(t)

    # Parágrafos = pausa maior (roteiros colados com Enter)
    if para_ms > 0:
        t = re.sub(r"\n\n+", f'<break time="{para_ms}ms"/>', t)
    t = re.sub(r"\n+", " ", t)

    # Fim de frase (. ! ?)
    if sentence_ms > 0:
        t = re.sub(
            r"([.!?])(\s+)",
            lambda m: f'{m.group(1)}<break time="{sentence_ms}ms"/>{m.group(2)}',
            t,
        )

    # Ponto e vírgula
    if semi_ms > 0:
        t = re.sub(
            r"([;])(\s+)",
            lambda m: f'{m.group(1)}<break time="{semi_ms}ms"/>{m.group(2)}',
            t,
        )

    # Vírgula (evita "3,14" ou similares: só , seguido de espaço e não entre dígitos colados)
    if comma_ms > 0:
        t = re.sub(
            r"(?<!\d)(,)(\s+)(?!\d)",
            lambda m: f'{m.group(1)}<break time="{comma_ms}ms"/>{m.group(2)}',
            t,
        )

    rate = _speech_rate_percent(settings)
    inner = f'<prosody rate="{rate}">{t}</prosody>'
    return f"<speak>{inner}</speak>"
