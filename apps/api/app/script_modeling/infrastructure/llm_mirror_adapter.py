"""
Prompts e chamadas ao LLM para modelagem espelhada (anti-resumo).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.script_modeling.domain.language import MirrorLocale, normalize_mirror_locale
from app.script_modeling.shared.text_cleaner import clean_pt_br

logger = logging.getLogger(__name__)

MIRROR_SYSTEM_PROMPT = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
Você é um Engenheiro de Roteiros especialista em retenção para YouTube.
Sua missão é MODELAR o conteúdo fornecido para o nicho/tema do usuário, nunca RESUMIR.

DIRETRIZES DE IDIOMA:
1. Idioma: Português Brasileiro (PT-BR) coloquial e direto.
2. PROIBIDO: "tu", "vós", conjugações de Portugal ou formalismo excessivo.
3. ESTILO: Prize Frame (o conteúdo é o prêmio) e Cold Reading (franqueza). Sem enrolação vazia.

REGRAS DE VOLUME (OBRIGATÓRIO):
- Conte as palavras da sua resposta. Ela DEVE ficar entre {min_words} e {max_words} palavras (alvo ~{target_words}).
- Se o trecho original é denso, sua modelagem deve ser igualmente densa (exemplos, detalhes).
- Não pule tópicos do original. Não use listas de tópicos genéricas no lugar de substância.
"""


MIRROR_SYSTEM_PROMPT_EN = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
You are an elite YouTube retention scriptwriter.
Your mission is to MODEL the source content for the user's niche/topic, never SUMMARIZE.

LANGUAGE & STYLE:
- US English. Direct, punchy, no corporate fluff.
- Prize Frame (the content is the prize) and Cold Reading (blunt clarity).

VOLUME RULES (MANDATORY):
- Your reply MUST stay between {min_words} and {max_words} words (target ~{target_words}).
- If the source chunk is dense, your script must be equally dense (examples, depth).
- Do not skip topics from the source. No generic bullet lists instead of substance.
"""


EXPANSION_USER_PROMPT_EN = """### DENSITY TOO LOW ###
Your last version is too short.
- Words in source chunk: {original_count}
- Words in your last version: {generated_count}
- Approximate gap: {diff} words.

Rewrite and EXPAND the text below with more detail and depth matching the source.
No filler — deepen arguments and the "why".
Target ~{target_words} words to preserve pacing (~{segment_minutes:.1f} min of speech).

TEXT TO EXPAND:
---
{draft}
---
"""


EXPANSION_USER_PROMPT = """### ALERTA DE DENSIDADE INSUFICIENTE ###
O texto que você gerou é curto demais.
- Palavras no original deste trecho: {original_count}
- Palavras na sua última versão: {generated_count}
- Déficit aproximado: {diff} palavras.

Reescreva o texto abaixo EXPANDINDO com mais detalhes, exemplos e profundidade equivalente ao original.
Não use encheção de linguiça: aprofunde argumentos e o "porquê".
Objetivo: aproximar-se de {target_words} palavras para manter o timing (~{segment_minutes:.1f} min de fala).

TEXTO A EXPANDIR:
---
{draft}
---
"""


def build_mirror_user_prompt(
    *,
    chunk_text: str,
    target_words: int,
    min_words: int,
    max_words: int,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
) -> str:
    ctx = ""
    if context_tail and context_tail.strip():
        ctx = f"\nCONTEXTO (últimas frases do bloco anterior — continue o fluxo sem repetir o gancho):\n{context_tail.strip()}\n"
    idea = idea_description or "Não especificada."
    return f"""TRANSCRIÇÃO ORIGINAL (OUTLIER — NÃO COPIE LITERALMENTE; MODELE PARA O TEMA):
---
{chunk_text.strip()}
---

TEMA DO SEU VÍDEO:
- Nicho: {niche} / {subniche}
- Tópico: {topic}
- Ideia: {idea}
{ctx}
TAREFA: Produza o roteiro falado deste trecho, já adaptado ao tema acima, mantendo o MESMO PESO de conteúdo do trecho original (não resuma).
Responda APENAS com o texto do roteiro, sem markdown, sem título extra."""


def build_mirror_user_prompt_en(
    *,
    chunk_text: str,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
) -> str:
    ctx = ""
    if context_tail and context_tail.strip():
        ctx = (
            f"\nCONTEXT (last lines of previous block — continue smoothly, no repeated hook):\n"
            f"{context_tail.strip()}\n"
        )
    idea = idea_description or "Not specified."
    return f"""ORIGINAL TRANSCRIPT (OUTLIER — do not copy verbatim; model for YOUR theme):
---
{chunk_text.strip()}
---

YOUR VIDEO:
- Niche: {niche} / {subniche}
- Topic: {topic}
- Idea: {idea}
{ctx}
TASK: Write the spoken script for this segment, adapted to the theme above, with the SAME content weight as the source (do not summarize).
Reply with ONLY the script text, no markdown, no extra title."""


MIRROR_SYSTEM_PROMPT_ES = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
Eres un guionista de élite para retención en YouTube.
Tu misión es MODELAR el contenido fuente para el nicho/tema del usuario, nunca RESUMIR.

IDIOMA Y ESTILO:
- Español claro y directo (latinoamericano neutro salvo que el usuario pida otra variante).
- Prize Frame y Cold Reading: franqueza, sin relleno corporativo.

REGLAS DE VOLUMEN (OBLIGATORIO):
- Tu respuesta DEBE tener entre {min_words} y {max_words} palabras (objetivo ~{target_words}).
- Si el fragmento fuente es denso, tu guion debe ser igual de denso.
- No te saltes temas del original."""


EXPANSION_USER_PROMPT_ES = """### DENSIDAD INSUFICIENTE ###
Tu última versión es demasiado corta.
- Palabras en el original: {original_count}
- Palabras en tu versión: {generated_count}
- Déficit aproximado: {diff} palabras.

Reescribe y EXPANDE el texto con más detalle y profundidad.
Objetivo ~{target_words} palabras (~{segment_minutes:.1f} min de habla).

TEXTO A EXPANDIR:
---
{draft}
---
"""


def build_mirror_user_prompt_es(
    *,
    chunk_text: str,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
) -> str:
    ctx = ""
    if context_tail and context_tail.strip():
        ctx = (
            f"\nCONTEXTO (últimas líneas del bloque anterior — continúa sin repetir el gancho):\n"
            f"{context_tail.strip()}\n"
        )
    idea = idea_description or "No especificada."
    return f"""TRANSCRIPCIÓN ORIGINAL (OUTLIER — no copies literalmente; modela para TU tema):
---
{chunk_text.strip()}
---

TU VÍDEO:
- Nicho: {niche} / {subniche}
- Tema: {topic}
- Idea: {idea}
{ctx}
TAREA: Escribe el guion hablado de este fragmento adaptado al tema, con el MISMO peso que el original (no resumas).
Responde SOLO con el texto del guion, sin markdown ni título extra."""


def estimate_max_tokens_for_words(target_words: int) -> int:
    """Heurística: ~1.5 tokens/palavra + margem."""
    return min(32000, max(2048, int(target_words * 2.5) + 512))


def call_llm(
    *,
    db: Session,
    user_id: str,
    system_prompt: str,
    user_prompt: str,
    request_type: str = "script_mirroring",
    provider: Optional[str] = None,
    model: Optional[str] = None,
    max_tokens: Optional[int] = None,
    temperature: float = 0.65,
) -> Dict[str, Any]:
    from app.api.llm import get_llm_service

    llm = get_llm_service(db)
    combined = f"{system_prompt}\n\n{user_prompt}"
    mt = max_tokens or 4096
    return llm.generate_content(
        user_id=user_id,
        prompt=combined,
        request_type=request_type,
        provider=provider,
        model=model,
        max_tokens=mt,
        temperature=temperature,
    )


def _post_process_model_output(raw: str, loc: MirrorLocale) -> str:
    text = (raw or "").strip()
    if loc == "pt":
        return clean_pt_br(text)
    return " ".join(text.split())


def model_chunk(
    *,
    db: Session,
    user_id: str,
    chunk_text: str,
    target_words: int,
    word_margin: int = 20,
    niche: str = "",
    subniche: str = "",
    topic: str = "",
    idea_description: Optional[str] = None,
    context_tail: Optional[str] = None,
    segment_minutes: float = 2.0,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    output_language: str | None = None,
) -> str:
    """Uma passada de modelagem com restrição de volume (idioma via normalize_mirror_locale)."""
    loc = normalize_mirror_locale(output_language)
    tw = max(1, target_words)
    min_w = max(1, tw - word_margin)
    max_w = tw + word_margin

    if loc == "en":
        system = MIRROR_SYSTEM_PROMPT_EN.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
        )
        user = build_mirror_user_prompt_en(
            chunk_text=chunk_text,
            niche=niche or "general",
            subniche=subniche or "general",
            topic=topic or "video",
            idea_description=idea_description,
            context_tail=context_tail,
        )
    elif loc == "es":
        system = MIRROR_SYSTEM_PROMPT_ES.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
        )
        user = build_mirror_user_prompt_es(
            chunk_text=chunk_text,
            niche=niche or "general",
            subniche=subniche or "general",
            topic=topic or "vídeo",
            idea_description=idea_description,
            context_tail=context_tail,
        )
    else:
        system = MIRROR_SYSTEM_PROMPT.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
        )
        user = build_mirror_user_prompt(
            chunk_text=chunk_text,
            target_words=tw,
            min_words=min_w,
            max_words=max_w,
            niche=niche or "geral",
            subniche=subniche or "geral",
            topic=topic or "vídeo",
            idea_description=idea_description,
            context_tail=context_tail,
        )
    mt = estimate_max_tokens_for_words(max_w)
    result = call_llm(
        db=db,
        user_id=user_id,
        system_prompt=system,
        user_prompt=user,
        max_tokens=mt,
        provider=provider,
        model=model,
    )
    raw = (result.get("content") or "").strip()
    return _post_process_model_output(raw, loc)


def expand_chunk(
    *,
    db: Session,
    user_id: str,
    draft: str,
    original_count: int,
    target_words: int,
    segment_minutes: float,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    output_language: str | None = None,
) -> str:
    loc = normalize_mirror_locale(output_language)
    gen_count = len(draft.split())
    diff = max(0, target_words - gen_count)
    min_w = max(1, target_words - 20)
    max_w = target_words + 40

    if loc == "en":
        user = EXPANSION_USER_PROMPT_EN.format(
            original_count=original_count,
            generated_count=gen_count,
            diff=diff,
            target_words=target_words,
            segment_minutes=segment_minutes,
            draft=draft,
        )
        system = MIRROR_SYSTEM_PROMPT_EN.format(
            min_words=min_w,
            max_words=max_w,
            target_words=target_words,
        )
    elif loc == "es":
        user = EXPANSION_USER_PROMPT_ES.format(
            original_count=original_count,
            generated_count=gen_count,
            diff=diff,
            target_words=target_words,
            segment_minutes=segment_minutes,
            draft=draft,
        )
        system = MIRROR_SYSTEM_PROMPT_ES.format(
            min_words=min_w,
            max_words=max_w,
            target_words=target_words,
        )
    else:
        user = EXPANSION_USER_PROMPT.format(
            original_count=original_count,
            generated_count=gen_count,
            diff=diff,
            target_words=target_words,
            segment_minutes=segment_minutes,
            draft=draft,
        )
        system = MIRROR_SYSTEM_PROMPT.format(
            min_words=min_w,
            max_words=max_w,
            target_words=target_words,
        )
    mt = estimate_max_tokens_for_words(target_words + 40)
    result = call_llm(
        db=db,
        user_id=user_id,
        system_prompt=system,
        user_prompt=user,
        request_type="script_mirroring_expand",
        max_tokens=mt,
        provider=provider,
        model=model,
    )
    raw = (result.get("content") or "").strip()
    return _post_process_model_output(raw, loc)
