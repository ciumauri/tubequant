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

# ---------------------------------------------------------------------------
# Dicionário de personalidade de gancho (primeiro chunk do vídeo)
# ---------------------------------------------------------------------------
HOOK_STYLE_INSTRUCTIONS: dict[str, dict[str, str]] = {
    "pt": {
        "contra_intuitivo": (
            "ESTILO DE GANCHO: CONTRA-INTUITIVO (CRÍTICO). "
            "Ataque o senso comum: prove que o que todos fazem é a causa do fracasso deles. "
            "Desmonte um mito do nicho logo na primeira frase. "
            "Exemplo de tom: 'Você foi ensinado a X. É exatamente por isso que você nunca vai chegar a Y.' "
            "PROIBIDO: 'Olá', 'Seja bem-vindo', 'No vídeo de hoje', qualquer introdução suave."
        ),
        "resultado_negativo": (
            "ESTILO DE GANCHO: RESULTADO NEGATIVO (CRÍTICO). "
            "Foque na dor latente: mostre o desastre de quem ignora esse protocolo AGORA. "
            "Comece com o custo concreto da inação (dinheiro, tempo, posição social). "
            "PROIBIDO: abertura motivacional, clichê ou introdução suave."
        ),
        "descoberta_acidental": (
            "ESTILO DE GANCHO: DESCOBERTA ACIDENTAL (CRÍTICO). "
            "Tom de insider secret vazado: algo que você testou e ninguém mais sabe. "
            "Comece com 'Eu descobri acidentalmente...' ou 'Ninguém te conta isso porque...' "
            "PROIBIDO: 'Hoje vou ensinar', 'Neste vídeo', qualquer abertura de tutorial padrão."
        ),
        "beneficio_imediato": (
            "ESTILO DE GANCHO: BENEFÍCIO IMEDIATO (CRÍTICO). "
            "Promessa agressiva e concreta nos primeiros 10 segundos. "
            "Entregue o ganho real com número ou prazo: 'Nos próximos X minutos você vai [resultado específico].' "
            "PROIBIDO: rodeios, contextualização longa, introdução suave."
        ),
        "pergunta_provocativa": (
            "ESTILO DE GANCHO: PERGUNTA PROVOCATIVA (CRÍTICO). "
            "Agrida o ego ou a segurança do espectador com uma pergunta direta sobre competência ou conhecimento. "
            "Exemplo: 'Você realmente entende [tema] ou só acha que entende?' "
            "PROIBIDO: pergunta retórica fraca, abertura suave ou motivacional."
        ),
        "beneficio": (
            "ESTILO DE GANCHO: BENEFÍCIO (CRÍTICO). "
            "Abra com a promessa mais forte do vídeo. Ganho claro, direto, sem rodeios. "
            "PROIBIDO: 'Olá', 'Seja bem-vindo', qualquer introdução formal."
        ),
    },
    "en": {
        "contra_intuitivo": (
            "HOOK STYLE: COUNTER-INTUITIVE (CRITICAL). "
            "Attack conventional wisdom: prove that what everyone does is the cause of their failure. "
            "Dismantle a common myth in the niche from the very first sentence. "
            "Tone example: 'You were taught to X. That's exactly why you'll never reach Y.' "
            "FORBIDDEN: 'Hello', 'Welcome', 'In today's video', any soft intro."
        ),
        "resultado_negativo": (
            "HOOK STYLE: NEGATIVE RESULT (CRITICAL). "
            "Lead with latent pain: show the concrete disaster of ignoring this protocol RIGHT NOW. "
            "Open with the real cost of inaction (money, time, social standing). "
            "FORBIDDEN: motivational openers, clichés, soft intros."
        ),
        "descoberta_acidental": (
            "HOOK STYLE: ACCIDENTAL DISCOVERY (CRITICAL). "
            "Tone of a leaked insider secret: something you tested and nobody else knows. "
            "Start with 'I accidentally discovered...' or 'Nobody tells you this because...' "
            "FORBIDDEN: 'Today I'll teach', 'In this video', standard tutorial opener."
        ),
        "beneficio_imediato": (
            "HOOK STYLE: IMMEDIATE BENEFIT (CRITICAL). "
            "Aggressive, concrete promise in the first 10 seconds. "
            "Deliver the real gain with a number or timeframe: 'In the next X minutes you will [specific result].' "
            "FORBIDDEN: padding, long context-setting, soft intro."
        ),
        "pergunta_provocativa": (
            "HOOK STYLE: PROVOCATIVE QUESTION (CRITICAL). "
            "Challenge the viewer's ego or sense of security with a direct question about competence or knowledge. "
            "Example: 'Do you actually understand [topic] or do you just think you do?' "
            "FORBIDDEN: weak rhetorical questions, soft or motivational openers."
        ),
        "beneficio": (
            "HOOK STYLE: BENEFIT (CRITICAL). "
            "Open with the video's strongest promise. Clear gain, no fluff. "
            "FORBIDDEN: 'Hello', 'Welcome', any formal introduction."
        ),
    },
    "es": {
        "contra_intuitivo": (
            "ESTILO DE GANCHO: CONTRAINTUITIVO (CRÍTICO). "
            "Ataca el sentido común: demuestra que lo que todos hacen es la causa de su fracaso. "
            "Desmonta un mito del nicho desde la primera frase. "
            "Tono ejemplo: 'Te enseñaron a X. Por eso exactamente nunca llegarás a Y.' "
            "PROHIBIDO: 'Hola', 'Bienvenido', 'En el vídeo de hoy', cualquier intro suave."
        ),
        "resultado_negativo": (
            "ESTILO DE GANCHO: RESULTADO NEGATIVO (CRÍTICO). "
            "Enfócate en el dolor latente: muestra el desastre concreto de ignorar este protocolo AHORA. "
            "Abre con el costo real de la inacción (dinero, tiempo, posición). "
            "PROHIBIDO: aperturas motivacionales, clichés, intros suaves."
        ),
        "descoberta_acidental": (
            "ESTILO DE GANCHO: DESCUBRIMIENTO ACCIDENTAL (CRÍTICO). "
            "Tono de secreto filtrado: algo que probaste y nadie más sabe. "
            "Empieza con 'Descubrí accidentalmente...' o 'Nadie te dice esto porque...' "
            "PROHIBIDO: 'Hoy voy a enseñar', 'En este vídeo', apertura de tutorial estándar."
        ),
        "beneficio_imediato": (
            "ESTILO DE GANCHO: BENEFICIO INMEDIATO (CRÍTICO). "
            "Promesa agresiva y concreta en los primeros 10 segundos. "
            "Entrega el beneficio real con número o plazo: 'En los próximos X minutos vas a [resultado específico].' "
            "PROHIBIDO: rodeos, contextualización larga, intro suave."
        ),
        "pergunta_provocativa": (
            "ESTILO DE GANCHO: PREGUNTA PROVOCATIVA (CRÍTICO). "
            "Desafía el ego o la seguridad del espectador con una pregunta directa sobre competencia o conocimiento. "
            "Ejemplo: '¿Realmente entiendes [tema] o solo crees que sí?' "
            "PROHIBIDO: pregunta retórica débil, apertura suave o motivacional."
        ),
        "beneficio": (
            "ESTILO DE GANCHO: BENEFICIO (CRÍTICO). "
            "Abre con la promesa más fuerte del vídeo. Beneficio claro, sin rodeos. "
            "PROHIBIDO: 'Hola', 'Bienvenido', cualquier introducción formal."
        ),
    },
}

# ---------------------------------------------------------------------------
# Dicionário de estilos de CTA (último chunk do vídeo)
# ---------------------------------------------------------------------------
CTA_STYLE_INSTRUCTIONS: dict[str, dict[str, str]] = {
    "pt": {
        "desafio": (
            "REGRA DE ENCERRAMENTO: DESAFIO DE EXECUÇÃO. "
            "Termine com um desafio técnico de execução imediata. Tire o espectador da zona de conforto. "
            "PROIBIDO: 'Até a próxima', 'Espero que tenha gostado', 'Deixe um like', 'Se inscreva no canal'."
        ),
        "comunidade": (
            "REGRA DE ENCERRAMENTO: ESCASSEZ DE INFORMAÇÃO. "
            "Direcione para o ecossistema fechado (link na descrição) como o único caminho para o nível avançado. "
            "Tom de exclusividade: apenas quem entra no ecossistema acessa o protocolo completo. "
            "PROIBIDO: CTAs genéricos ou pedido de like/inscrição."
        ),
        "proximo_video": (
            "REGRA DE ENCERRAMENTO: LOOP DE CURIOSIDADE. "
            "Conecte o final deste vídeo a uma dúvida que só o próximo vídeo resolve. "
            "Aponte para o próximo conteúdo com uma promessa incompleta e urgente. "
            "PROIBIDO: encerramento genérico ou motivacional."
        ),
        "validacao_tribo": (
            "REGRA DE ENCERRAMENTO: VALIDAÇÃO DE TRIBO. "
            "Faça o espectador se sentir parte de uma elite que entendeu o código. "
            "Peça um sinal nos comentários para identificar quem realmente executou. "
            "PROIBIDO: 'Até a próxima', 'Espero que tenha gostado', qualquer encerramento de amador."
        ),
    },
    "en": {
        "desafio": (
            "CLOSING RULE: EXECUTION CHALLENGE. "
            "End with an immediate technical execution challenge. Push the viewer out of their comfort zone. "
            "FORBIDDEN: 'See you next time', 'Hope you liked it', 'Leave a like', 'Subscribe'."
        ),
        "comunidade": (
            "CLOSING RULE: INFORMATION SCARCITY. "
            "Direct to the closed ecosystem (link in description) as the only path to the advanced level. "
            "Tone of exclusivity: only those who join the ecosystem get the full protocol. "
            "FORBIDDEN: generic CTAs or like/subscribe requests."
        ),
        "proximo_video": (
            "CLOSING RULE: CURIOSITY LOOP. "
            "Connect the end of this video to a question only the next video resolves. "
            "Point to the next content with an incomplete, urgent promise. "
            "FORBIDDEN: generic or motivational closing."
        ),
        "validacao_tribo": (
            "CLOSING RULE: TRIBE VALIDATION. "
            "Make the viewer feel part of an elite who understood the code. "
            "Ask for a signal in the comments to identify who actually executed. "
            "FORBIDDEN: 'See you next time', 'Hope you liked it', any amateur closing."
        ),
    },
    "es": {
        "desafio": (
            "REGLA DE CIERRE: DESAFÍO DE EJECUCIÓN. "
            "Termina con un desafío técnico de ejecución inmediata. Saca al espectador de su zona de confort. "
            "PROHIBIDO: 'Hasta la próxima', 'Espero que les haya gustado', 'Dejen un like', 'Suscríbanse'."
        ),
        "comunidade": (
            "REGLA DE CIERRE: ESCASEZ DE INFORMACIÓN. "
            "Dirige al ecosistema cerrado (enlace en descripción) como único camino al nivel avanzado. "
            "Tono de exclusividad: solo quienes entran al ecosistema acceden al protocolo completo. "
            "PROHIBIDO: CTA genérico o petición de like/suscripción."
        ),
        "proximo_video": (
            "REGLA DE CIERRE: LOOP DE CURIOSIDAD. "
            "Conecta el final de este vídeo con una duda que solo el siguiente resuelve. "
            "Apunta al próximo contenido con una promesa incompleta y urgente. "
            "PROHIBIDO: cierre genérico o motivacional."
        ),
        "validacao_tribo": (
            "REGLA DE CIERRE: VALIDACIÓN DE TRIBU. "
            "Haz que el espectador se sienta parte de una élite que entendió el código. "
            "Pide una señal en los comentarios para identificar quién realmente ejecutó. "
            "PROHIBIDO: 'Hasta la próxima', 'Espero que les haya gustado', cualquier cierre amateur."
        ),
    },
}

# ---------------------------------------------------------------------------
# Lista negra para auditoria anti-alucinação
# ---------------------------------------------------------------------------
_AUDIT_BLACKLIST = [
    # Metáforas de aviação genéricas
    "decolar", "decolagem", "pista de pouso", "hangar", "cockpit",
    "apertar os cintos", "tripulação", "comandante", "acima das nuvens",
    "missed the take-off", "take-off", "takeoff",
    # Formalismos proibidos
    "seja bem-vindo", "sejam bem-vindos", "no vídeo de hoje",
    "olá pessoal", "olá, pessoal", "neste vídeo vou",
]

MIRROR_SYSTEM_PROMPT = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
Você é um Engenheiro de Roteiros especialista em retenção para YouTube.
Sua missão é MODELAR o conteúdo fornecido para o nicho/tema do usuário, nunca RESUMIR.

DIRETRIZES DE IDIOMA:
1. Idioma: Português Brasileiro (PT-BR) coloquial e direto.
2. PROIBIDO: "tu", "vós", conjugações de Portugal ou formalismo excessivo.
3. ESTILO: Prize Frame (o conteúdo é o prêmio) e Cold Reading (franqueza). Sem enrolação vazia.

ADERÊNCIA AO NICHO (OBRIGATÓRIO):
- Nicho do usuário: {niche} / {subniche}. Exemplos, analogias e mini-histórias DEVEM fazer sentido nesse nicho.
- PROIBIDO (salvo se o nicho/subnicho for explicitamente aviação, aeronáutica ou pilotagem): aviões, pilotos, hangares, pistas, cabine, altitude, plano de voo, jatos, hélice.
- Não desvie para outra indústria só para inflar texto. Tom profissional e coerente com o tema do vídeo.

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

NICHE LOCK (MANDATORY):
- User niche: {niche} / {subniche}. Examples, metaphors, and short stories MUST fit that niche.
- FORBIDDEN (unless niche/subniche is explicitly aviation/flying): aircraft, pilots, hangars, runways, cockpit, altitude, flight plans, jets, propellers.
- Do not pivot to unrelated industries to pad word count. Stay professional and on-topic.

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
    """
    Espelhamento estrutural: densidade e paralelismo frase a frase com o original.
    min_words/max_words permanecem na assinatura por compatibilidade com model_chunk;
    o system_prompt fixa a faixa; o user_prompt força anti-resumo.
    """
    _ = (min_words, max_words)  # faixa vem do system_prompt; mantidos na API por compatibilidade
    idea = idea_description or "Não especificada."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Início do roteiro."
    )
    return f"""VOCÊ DEVE ESPELHAR A DENSIDADE DO ORIGINAL.

TEMA DO VÍDEO: {topic}
IDEIA: {idea}
NICHO / SUBNICHO: {niche} / {subniche}

---
TRANSCRIÇÃO ORIGINAL (ESTRUTURA A SER SEGUIDA):
{chunk_stripped}
---
REGRAS INEGOCIÁVEIS:
1. Para cada afirmação no original, gere uma afirmação equivalente no nicho {niche}.
2. Se o original usa um exemplo de 3 frases, você DEVE criar um exemplo de 3 frases para {subniche}.
3. NÃO RESUMA. Se o original tem {orig_wc} palavras, seu texto deve ter aproximadamente {target_words} palavras.
4. Mantenha o fluxo de consciência do original, apenas trocando os objetos e cenários para o tema: {topic}.

CONTEXTO ANTERIOR (CONTINUE DAQUI):
{ctx_line}

RESPOSTA (Apenas o roteiro):"""


def build_mirror_user_prompt_en(
    *,
    chunk_text: str,
    target_words: int,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
) -> str:
    idea = idea_description or "Not specified."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Start of the script."
    )
    return f"""YOU MUST MIRROR THE SOURCE DENSITY.

VIDEO TOPIC: {topic}
IDEA: {idea}
NICHE / SUBNICHE: {niche} / {subniche}

---
ORIGINAL TRANSCRIPT (STRUCTURE TO FOLLOW):
{chunk_stripped}
---
NON-NEGOTIABLE RULES:
1. For each claim in the source, produce an equivalent claim in niche {niche}.
2. If the source uses a 3-sentence example, you MUST write a 3-sentence example for {subniche}.
3. DO NOT SUMMARIZE. The source has {orig_wc} words; your output should be approximately {target_words} words.
4. Preserve the source's flow of thought; only swap objects and scenarios to the theme: {topic}.

PRIOR CONTEXT (CONTINUE FROM HERE):
{ctx_line}

RESPONSE (script only):"""


MIRROR_SYSTEM_PROMPT_ES = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
Eres un guionista de élite para retención en YouTube.
Tu misión es MODELAR el contenido fuente para el nicho/tema del usuario, nunca RESUMIR.

IDIOMA Y ESTILO:
- Español claro y directo (latinoamericano neutro salvo que el usuario pida otra variante).
- Prize Frame y Cold Reading: franqueza, sin relleno corporativo.

ADHERENCIA AL NICHO (OBLIGATORIO):
- Nicho del usuario: {niche} / {subniche}. Ejemplos, analogías e historias cortas DEBEN encajar en ese nicho.
- PROHIBIDO (salvo que el nicho sea explícitamente aviación/aeronáutica): aviones, pilotos, hangares, pistas, cabina, altitud, plan de vuelo, jets, hélice.
- No cambies de industria solo para rellenar. Tono profesional y coherente con el tema.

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
    target_words: int,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
) -> str:
    idea = idea_description or "No especificada."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Inicio del guion."
    )
    return f"""DEBES ESPEJAR LA DENSIDAD DEL ORIGINAL.

TEMA DEL VIDEO: {topic}
IDEA: {idea}
NICHO / SUBNICHO: {niche} / {subniche}

---
TRANSCRIPCIÓN ORIGINAL (ESTRUCTURA A SEGUIR):
{chunk_stripped}
---
REGLAS INNEGOCIABLES:
1. Por cada afirmación del original, genera una equivalente en el nicho {niche}.
2. Si el original usa un ejemplo de 3 frases, DEBES crear un ejemplo de 3 frases para {subniche}.
3. NO RESUMAS. El original tiene {orig_wc} palabras; tu texto debe tener aproximadamente {target_words} palabras.
4. Mantén el hilo del original; solo cambia objetos y escenarios al tema: {topic}.

CONTEXTO PREVIO (CONTINÚA DESDE AQUÍ):
{ctx_line}

RESPUESTA (solo el guion):"""


def estimate_max_tokens_for_words(target_words: int) -> int:
    """Margem ampla para PT-BR denso e respostas longas sem corte abrupto (anti-resumo forçado)."""
    return min(32000, max(2048, int(target_words * 3.0) + 1024))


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


def audit_and_fix_script(
    *,
    db: Session,
    user_id: str,
    script: str,
    niche: str,
    loc: MirrorLocale,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Auditoria de higienização: detecta termos proibidos (aviação, formalismos) e pede
    ao LLM uma correção cirúrgica com temperatura baixa. Retorna o script original
    se não houver contaminação ou se a chamada ao LLM falhar.
    """
    found = [t for t in _AUDIT_BLACKLIST if t in script.lower()]
    if not found:
        return script

    logger.warning("Auditoria: termos proibidos detectados %s. Higienizando...", found)

    if loc == "en":
        system_audit = (
            "You are a precision script editor. Fix ONLY the flagged terms. "
            "Keep all data, numbers, and hacks intact. Maintain Cold Reading tone. "
            "Reply with the corrected script text only."
        )
        user_audit = (
            f"### SCRIPT AUDIT ###\n"
            f"Niche: {niche}\n"
            f"Flagged terms to replace: {', '.join(found)}\n\n"
            f"Replace each flagged term with an equivalent concept from the {niche} niche "
            f"(strategy, execution, engineering, finance — whatever fits). "
            f"Do not alter numbers, hacks, or the overall structure.\n\n"
            f"SCRIPT TO FIX:\n---\n{script}\n---\nCORRECTED SCRIPT:"
        )
    elif loc == "es":
        system_audit = (
            "Eres un editor de guiones de precisión. Corrige SOLO los términos marcados. "
            "Mantén todos los datos, números y hacks intactos. Tono Cold Reading. "
            "Responde solo con el texto corregido."
        )
        user_audit = (
            f"### AUDITORÍA DE GUION ###\n"
            f"Nicho: {niche}\n"
            f"Términos a reemplazar: {', '.join(found)}\n\n"
            f"Reemplaza cada término marcado por un concepto equivalente del nicho {niche} "
            f"(estrategia, ejecución, ingeniería, finanzas — lo que corresponda). "
            f"No alteres números, hacks ni la estructura general.\n\n"
            f"GUION A CORREGIR:\n---\n{script}\n---\nGUIÓN CORREGIDO:"
        )
    else:
        system_audit = (
            "Você é um editor de roteiros de precisão. Corrija APENAS os termos marcados. "
            "Mantenha todos os dados, números e hacks intactos. Tom Cold Reading. "
            "Responda apenas com o texto corrigido."
        )
        user_audit = (
            f"### AUDITORIA DE ROTEIRO ###\n"
            f"Nicho: {niche}\n"
            f"Termos detectados para substituir: {', '.join(found)}\n\n"
            f"Substitua cada termo marcado por um conceito equivalente do nicho {niche} "
            f"(estratégia, execução, engenharia, finanças — o que fizer sentido). "
            f"Não altere números, hacks ou a estrutura geral.\n\n"
            f"ROTEIRO PARA CORREÇÃO:\n---\n{script}\n---\nROTEIRO CORRIGIDO:"
        )

    try:
        result = call_llm(
            db=db,
            user_id=user_id,
            system_prompt=system_audit,
            user_prompt=user_audit,
            request_type="script_mirroring_audit",
            max_tokens=estimate_max_tokens_for_words(len(script.split()) + 50),
            temperature=0.2,
            provider=provider,
            model=model,
        )
        fixed = (result.get("content") or "").strip()
        return _post_process_model_output(fixed, loc) if fixed else script
    except Exception as exc:  # noqa: BLE001
        logger.warning("Auditoria LLM falhou (%s); retornando roteiro original.", exc)
        return script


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
    hook_style: Optional[str] = None,
    cta_style: Optional[str] = None,
    is_first_chunk: bool = False,
    is_last_chunk: bool = False,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    output_language: str | None = None,
) -> str:
    """
    Modela um chunk de transcrição para o nicho/tema do usuário.

    Parâmetros de personalidade:
    - hook_style: estilo de gancho selecionado no dashboard (injetado no system do primeiro chunk).
    - cta_style: tipo de CTA para o encerramento (injetado no system do último chunk).
    - is_first_chunk: se True, injeta instrução de gancho no system prompt.
    - is_last_chunk: se True, injeta instrução de CTA no system prompt.
    """
    loc = normalize_mirror_locale(output_language)
    tw = max(1, target_words)
    min_w = max(1, tw - word_margin)
    max_w = tw + word_margin
    lang_key = loc if loc in ("en", "es") else "pt"

    if loc == "en":
        system = MIRROR_SYSTEM_PROMPT_EN.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
            niche=niche or "general",
            subniche=subniche or "general",
        )
        user = build_mirror_user_prompt_en(
            chunk_text=chunk_text,
            target_words=tw,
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
            niche=niche or "general",
            subniche=subniche or "general",
        )
        user = build_mirror_user_prompt_es(
            chunk_text=chunk_text,
            target_words=tw,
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
            niche=niche or "geral",
            subniche=subniche or "geral",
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

    # Injeção de personalidade de gancho (primeiro chunk)
    if is_first_chunk and hook_style:
        hook_instr = (
            HOOK_STYLE_INSTRUCTIONS.get(lang_key, {}).get(hook_style)
            or HOOK_STYLE_INSTRUCTIONS.get(lang_key, {}).get("beneficio")
        )
        if hook_instr:
            system = f"{system}\n\nREGRAS DE GANCHO (CRÍTICO — PRIORIDADE MÁXIMA):\n{hook_instr}"
            logger.debug("Hook style '%s' injetado no system prompt (primeiro chunk).", hook_style)

    # Injeção de CTA (último chunk)
    if is_last_chunk and cta_style:
        cta_instr = CTA_STYLE_INSTRUCTIONS.get(lang_key, {}).get(cta_style)
        if cta_instr:
            system = f"{system}\n\n{cta_instr}"
            logger.debug("CTA style '%s' injetado no system prompt (último chunk).", cta_style)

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
    generated_text = _post_process_model_output(raw, loc)

    # Loop de expansão automático: se veio curto (<80% do alvo), expande uma vez
    gen_word_count = len(generated_text.split())
    if gen_word_count < int(tw * 0.8):
        logger.info(
            "Déficit de densidade no model_chunk (%s/%s palavras). Expandindo uma vez.",
            gen_word_count,
            tw,
        )
        generated_text = expand_chunk(
            db=db,
            user_id=user_id,
            draft=generated_text,
            original_count=len(chunk_text.split()),
            target_words=tw,
            segment_minutes=segment_minutes,
            niche=niche,
            subniche=subniche,
            provider=provider,
            model=model,
            output_language=output_language,
        )

    # Auditoria anti-alucinação (termos de aviação, formalismos proibidos)
    generated_text = audit_and_fix_script(
        db=db,
        user_id=user_id,
        script=generated_text,
        niche=niche or "geral",
        loc=loc,
        provider=provider,
        model=model,
    )

    return generated_text


def expand_chunk(
    *,
    db: Session,
    user_id: str,
    draft: str,
    original_count: int,
    target_words: int,
    segment_minutes: float,
    niche: str = "",
    subniche: str = "",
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
            niche=niche or "general",
            subniche=subniche or "general",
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
            niche=niche or "general",
            subniche=subniche or "general",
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
            niche=niche or "geral",
            subniche=subniche or "geral",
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
