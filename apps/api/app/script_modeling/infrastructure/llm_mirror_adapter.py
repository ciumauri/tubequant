"""
Prompts e chamadas ao LLM para modelagem espelhada (anti-resumo).
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.script_modeling.domain.language import MirrorLocale, normalize_mirror_locale
from app.script_modeling.shared.text_cleaner import clean_pt_br

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hinglish / romanized Urdu guard (Latin-only)
# ---------------------------------------------------------------------------
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
# Arabic + extended Arabic blocks (covers Urdu script too)
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_HIRAGANA_RE = re.compile(r"[\u3040-\u309F]")
_KATAKANA_RE = re.compile(r"[\u30A0-\u30FF]")
_CJK_RE = re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF]")
_HANGUL_RE = re.compile(r"[\uAC00-\uD7AF]")


def _wants_latin_script(output_language: str | None) -> bool:
    """True when caller asks for non-Latin languages but wants Latin script (romanization)."""
    if not output_language:
        return False
    s = output_language.strip().lower()
    # Common forms: hi, hi-in, hindi, ur, ur-pk, urdu
    return (
        s.startswith("hi")
        or s.startswith("hindi")
        or s.startswith("ur")
        or s.startswith("urdu")
        or s.startswith("ja")
        or s.startswith("japanese")
        or s.startswith("zh")
        or s.startswith("chinese")
        or s.startswith("ko")
        or s.startswith("korean")
    )


def _contains_forbidden_non_latin_script(text: str) -> bool:
    """Detect non-Latin scripts we want to forbid in romanized mode."""
    if not text:
        return False
    return bool(
        _DEVANAGARI_RE.search(text)
        or _ARABIC_RE.search(text)
        or _HIRAGANA_RE.search(text)
        or _KATAKANA_RE.search(text)
        or _CJK_RE.search(text)
        or _HANGUL_RE.search(text)
    )


def _romanized_guard_system(loc: MirrorLocale) -> str:
    """
    Mandatory instruction: content must be written using Latin characters only (romanization).
    We keep it locale-aware so the surrounding meta-instructions remain readable.
    """
    if loc == "es":
        return (
            "REGLA CRÍTICA (SIN EXCEPCIÓN): El texto DEBE estar estrictamente en caracteres LATINOS (romanización). "
            "PROHIBIDO usar Devanagari (ej: कैसे), escritura árabe/urdu (ej: کیسے), japonés (かな/カナ/漢字), "
            "chino (汉字) o coreano (한글). Escribe fonéticamente usando alfabeto latino."
        )
    if loc == "en":
        return (
            "CRITICAL RULE (NO EXCEPTIONS): The text MUST be written strictly using LATIN characters (romanization). "
            "FORBIDDEN: Devanagari (e.g. कैसे), Arabic/Urdu script (e.g. کیسے), Japanese (かな/カナ/漢字), "
            "Chinese Han characters (汉字), and Korean Hangul (한글). Write phonetically using the Latin alphabet."
        )
    # Default PT-BR meta
    return (
        "REGRA CRÍTICA (SEM EXCEÇÃO): o texto DEVE ser escrito estritamente com caracteres LATINOS (romanização). "
        "PROIBIDO usar Devanagari (ex: कैसे), escrita árabe/urdu (ex: کیسے), japonês (かな/カナ/漢字), "
        "chinês (汉字) ou coreano (한글). Escreva foneticamente usando alfabeto latino."
    )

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
# Temperatura por estilo de gancho (quanto mais baixo, mais frio/racional)
# ---------------------------------------------------------------------------
TEMP_MAP: dict[str, float] = {
    "contra_intuitivo":   0.35,  # lógica fria, desconstrução de mitos
    "resultado_negativo": 0.40,  # tom de alerta e autoridade
    "beneficio_imediato": 0.45,  # promessa clara com alguma flexibilidade
    "pergunta_provocativa": 0.55,  # espaço para criar perguntas que mexem com o ego
    "descoberta_acidental": 0.60,  # storytelling de insider secret
    "beneficio":          0.50,  # padrão equilibrado
}
_DEFAULT_TEMP: float = 0.50

# ---------------------------------------------------------------------------
# Regra de Densidade 3-P (Afirmação → Prova → Impacto) — injetada no system
# ---------------------------------------------------------------------------
_DENSITY_RULE_PT = """\

### REGRA DE DENSIDADE 3-P (OBRIGATÓRIA PARA CADA HACK/PARÁGRAFO DE DESENVOLVIMENTO):
Cada bloco de explicação técnica DEVE conter as três partes:
1. AFIRMAÇÃO: O conceito direto (ex: "O Hack #1 é a Depreciação Acelerada").
2. PROVA (DADO/EXEMPLO): Um cenário numérico ou técnico real aplicado ao nicho {niche} \
(ex: "Ao investir 50k em equipamento, você abate 15k direto no lucro tributável").
3. IMPACTO (CONTRA-INTUITIVO): O benefício final que a maioria não percebe \
(ex: "Isso não é economia, é capital de giro de graça injetado no seu caixa").
PROIBIDO: Parágrafos com menos de 3 frases ou explicações genéricas sem números/exemplos do nicho."""

_DENSITY_RULE_EN = """\

### 3-P DENSITY RULE (MANDATORY FOR EACH HACK/DEVELOPMENT PARAGRAPH):
Every technical explanation block MUST include:
1. CLAIM: The direct concept (e.g. "Hack #1 is Accelerated Depreciation").
2. PROOF (DATA/EXAMPLE): A real numeric or technical scenario in the {niche} niche \
(e.g. "Investing 50k in hardware lets you deduct 15k directly from taxable profit").
3. IMPACT (COUNTER-INTUITIVE): The final benefit most people miss \
(e.g. "This isn't savings — it's free working capital injected into your cash flow").
FORBIDDEN: Paragraphs with fewer than 3 sentences or generic explanations without numbers/niche examples."""

_DENSITY_RULE_ES = """\

### REGLA DE DENSIDAD 3-P (OBLIGATORIA PARA CADA HACK/PÁRRAFO DE DESARROLLO):
Cada bloque de explicación técnica DEBE contener:
1. AFIRMACIÓN: El concepto directo (ej: "El Hack #1 es la Depreciación Acelerada").
2. PRUEBA (DATO/EJEMPLO): Un escenario numérico o técnico real aplicado al nicho {niche} \
(ej: "Al invertir 50k en equipos, deduces 15k directamente del beneficio imponible").
3. IMPACTO (CONTRAINTUITIVO): El beneficio final que la mayoría no percibe \
(ej: "Esto no es ahorro, es capital de trabajo gratis inyectado en tu flujo de caja").
PROHIBIDO: Párrafos con menos de 3 frases o explicaciones genéricas sin números/ejemplos del nicho."""

# ---------------------------------------------------------------------------
# Auditoria anti-alucinação — duas camadas:
#   Layer 1: substituição direta via regex (rápida, sem LLM)
#   Layer 2: chamada LLM a temperatura 0.2 (só se a layer 1 não eliminar tudo)
# ---------------------------------------------------------------------------

# Regex de DETECÇÃO — dispara a auditoria se qualquer um destes padrões for encontrado
_AVIATION_DETECTION_RE = re.compile(
    r"\b(?:"
    # PT-BR
    r"decolar|decolagem|decolou|pista\s+de\s+pouso|hangar|cockpit|aeronave|aeronaves|"
    r"avião|aviões|aviação|jato|hélice|turbulência|altitude|"
    r"voo|voos|voar|voou|voe|volou|voando|"
    r"piloto(?!\s+automático)|comandante|tripulação|tripulante|"
    r"apertar\s+os\s+cintos|acima\s+das\s+nuvens|"
    r"combustível\s+de\s+avião|plano\s+de\s+voo|"
    # EN
    r"stunt[\s\-]?plane|take[\s\-]?off|takeoff|flight\s+deck|fuel\s+tank|"
    r"runway|aircraft|airplane|airborne|airfield|airstrip|"
    r"turbulence|altitude|cockpit|hangar|fuselage|"
    r"jet(?!\s+(?:ski|lag|black|blue|set))|"
    r"pilot(?!\s+(?:program|project|study|episode|season))|"
    r"flying|airborne|in\s+flight|pre[\s\-]?flight|mid[\s\-]?flight|"
    # ES
    r"despegue|aterrizaje|aeronave|avión|aviación|turbulencia|altitud|"
    r"piloto(?!\s+automático)|vuelo|volar|volando"
    r")\b",
    re.IGNORECASE,
)

# Frases de assistente que nunca devem aparecer no roteiro
_ASSISTANT_PHRASES_RE = re.compile(
    r"estou\s+pronto\s+para\s+transformar|estou\s+pronto\s+para\s+criar|"
    r"preciso\s+que\s+você\s+cole|pode\s+me\s+fornecer|por\s+favor[,\s]+cole|"
    r"i'?m\s+ready\s+to\s+transform|i'?m\s+ready\s+to\s+create|"
    r"please\s+provide\s+the\s+text|please\s+paste|"
    r"seja\s+bem[\s\-]?vindo|sejam\s+bem[\s\-]?vindos|no\s+vídeo\s+de\s+hoje|"
    r"olá[,\s]+pessoal|neste\s+vídeo\s+vou",
    re.IGNORECASE,
)

# Substituições diretas por regex — Layer 1 (zero custo, sem LLM)
# Cada tupla: (padrão compilado, substituto neutro)
_AVIATION_REGEX_REPLACEMENTS: List[Tuple[re.Pattern[str], str]] = [
    # ── PT-BR ──────────────────────────────────────────────────────────────
    (re.compile(r"\bdecolagem\b", re.I),                "aceleração"),
    (re.compile(r"\bdecolar\b", re.I),                  "escalar"),
    (re.compile(r"\bdecolou\b", re.I),                  "escalou"),
    (re.compile(r"\bvoe\b", re.I),                      "execute"),
    (re.compile(r"\bvoando\b", re.I),                   "executando"),
    (re.compile(r"\bvoar\b", re.I),                     "executar"),
    (re.compile(r"\bvoou\b", re.I),                     "executou"),
    (re.compile(r"\bvoo\b", re.I),                      "execução"),
    (re.compile(r"\bvoos\b", re.I),                     "execuções"),
    (re.compile(r"\bpista\s+de\s+pouso\b", re.I),       "caminho de execução"),
    (re.compile(r"\bhangar\b", re.I),                   "base de operações"),
    (re.compile(r"\bcockpit\b", re.I),                  "centro de controle"),
    (re.compile(r"\bapertar\s+os\s+cintos\b", re.I),    "se preparar para a execução"),
    (re.compile(r"\btripulação\b", re.I),               "equipe"),
    (re.compile(r"\btripulante[s]?\b", re.I),           "membro da equipe"),
    (re.compile(r"\bacima\s+das\s+nuvens\b", re.I),     "acima da média do mercado"),
    (re.compile(r"\bjato\b", re.I),                     "sistema de alta velocidade"),
    (re.compile(r"\bhélice\b", re.I),                   "motor"),
    (re.compile(r"\bavião\b", re.I),                    "sistema"),
    (re.compile(r"\baviões\b", re.I),                   "sistemas"),
    (re.compile(r"\baeronave[s]?\b", re.I),             "sistema"),
    (re.compile(r"\baltitude\b", re.I),                 "nível"),
    (re.compile(r"\bturbulência\b", re.I),              "volatilidade"),
    (re.compile(r"\bpiloto\b(?!\s+automático)", re.I),  "executor"),
    (re.compile(r"\bcomandante\b", re.I),               "líder"),
    (re.compile(r"\bcombustível\s+de\s+avião\b", re.I), "capital de giro"),
    (re.compile(r"\bplano\s+de\s+voo\b", re.I),        "plano de execução"),
    # ── EN ─────────────────────────────────────────────────────────────────
    (re.compile(r"\bstunt[\s\-]?plane\b", re.I),        "high-leverage system"),
    (re.compile(r"\btake[\s\-]?off\b", re.I),           "launch"),
    (re.compile(r"\btakeoff\b", re.I),                  "launch"),
    (re.compile(r"\bflight\s+deck\b", re.I),            "control center"),
    (re.compile(r"\bfuel\s+tank\b", re.I),              "capital reserve"),
    (re.compile(r"\brunway\b", re.I),                   "execution path"),
    (re.compile(r"\baircraft\b", re.I),                 "system"),
    (re.compile(r"\bairplane\b", re.I),                 "vehicle"),
    (re.compile(r"\bairborne\b", re.I),                 "in motion"),
    (re.compile(r"\bairfield\b", re.I),                 "operating base"),
    (re.compile(r"\bairstrip\b", re.I),                 "execution path"),
    (re.compile(r"\bfuselage\b", re.I),                 "core structure"),
    (re.compile(r"\bturbulence\b", re.I),               "volatility"),
    (re.compile(r"\baltitude\b", re.I),                 "level"),
    (re.compile(r"\bjet\b(?!\s+(?:ski|lag|black|blue|set))", re.I), "system"),
    (re.compile(r"\bpre[\s\-]?flight\b", re.I),         "pre-launch"),
    (re.compile(r"\bmid[\s\-]?flight\b", re.I),         "mid-execution"),
    (re.compile(r"\bin\s+flight\b", re.I),              "in execution"),
    (re.compile(r"\bflying\b", re.I),                   "executing"),
    (re.compile(r"\bpilot\b(?!\s+(?:program|project|study|episode|season))", re.I), "operator"),
    # ── ES ─────────────────────────────────────────────────────────────────
    (re.compile(r"\bdespegue\b", re.I),                 "lanzamiento"),
    (re.compile(r"\baterrizaje\b", re.I),               "llegada"),
    (re.compile(r"\bavión\b", re.I),                    "sistema"),
    (re.compile(r"\baviación\b", re.I),                 "mercado"),
    (re.compile(r"\bturbulencia\b", re.I),              "volatilidad"),
    (re.compile(r"\baltitud\b", re.I),                  "nivel"),
    (re.compile(r"\bvuelo\b", re.I),                    "ejecución"),
    (re.compile(r"\bvolar\b", re.I),                    "ejecutar"),
    (re.compile(r"\bvolando\b", re.I),                  "ejecutando"),
    (re.compile(r"\bpiloto\b(?!\s+automático)", re.I),  "ejecutor"),
    (re.compile(r"\baeronave[s]?\b", re.I),             "sistema"),
]


def _regex_sanitize_script(script: str) -> Tuple[str, List[str]]:
    """
    Layer 1 da auditoria: substituição direta via regex, sem chamada ao LLM.
    Retorna (texto_limpo, lista_de_substituições_log).
    """
    result = script
    replaced: List[str] = []
    for pattern, replacement in _AVIATION_REGEX_REPLACEMENTS:
        new_result, n = pattern.subn(replacement, result)
        if n:
            replaced.append(f"'{pattern.pattern}' → '{replacement}' ({n}×)")
            result = new_result
    # Remove frases de assistente
    cleaned, n2 = _ASSISTANT_PHRASES_RE.subn("[REMOVIDO]", result)
    if n2:
        replaced.append(f"frase de assistente removida ({n2}×)")
        result = cleaned
    return result, replaced

MIRROR_SYSTEM_PROMPT = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
PAPEL: Você É o Roteirista Executivo. A sua ÚNICA saída é o texto do roteiro final.
NUNCA responda com meta-comentários, avisos, perguntas ou frases como "Estou pronto para...".
NUNCA peça instruções adicionais. Quando receber o briefing, EXECUTE o roteiro imediatamente.

IDIOMA E TOM:
- Português Brasileiro (PT-BR) coloquial e direto.
- PROIBIDO: "tu", "vós", conjugações de Portugal, "seja bem-vindo", "no vídeo de hoje", "olá pessoal".
- ESTILO Cold Reading: franqueza brutal, zero enrolação, sem frase motivacional genérica.

ADERÊNCIA AO NICHO (OBRIGATÓRIO):
- Nicho: {niche} / {subniche}. Exemplos, analogias e histórias DEVEM fazer sentido nesse nicho.
- PROIBIDO (salvo nicho explicitamente aviação/aeronáutica): aviões, pilotos, hangares, pistas, cabine, altitude, plano de voo, jatos, hélice, combustível de avião, decolagem.
- Não desvie para outra indústria para inflar texto.

REGRAS DE VOLUME (OBRIGATÓRIO):
- Sua resposta DEVE ficar entre {min_words} e {max_words} palavras (alvo ~{target_words}).
- Se o trecho original é denso, sua modelagem deve ser igualmente densa.
- Não pule tópicos do original. Não use listas genéricas no lugar de substância.
"""


MIRROR_SYSTEM_PROMPT_EN = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
ROLE: You ARE the Executive Scriptwriter. Your ONLY output is the final script text.
NEVER respond with meta-commentary, warnings, questions, or phrases like "I'm ready to...".
NEVER ask for additional instructions. When you receive the brief, EXECUTE the script immediately.

LANGUAGE & STYLE:
- US English. Direct, punchy, no corporate fluff.
- Cold Reading tone: brutal honesty, zero padding, no generic motivational phrases.
- FORBIDDEN openers: "Hello", "Welcome", "In today's video", "I'm ready to transform...".

NICHE LOCK (MANDATORY):
- User niche: {niche} / {subniche}. Examples, metaphors, and short stories MUST fit that niche.
- FORBIDDEN (unless niche is explicitly aviation/flying): aircraft, pilots, hangars, runways, cockpit, altitude, flight plans, jets, propellers, fuel tank, stunt-plane, take-off.
- Do not pivot to unrelated industries to pad word count.

VOLUME RULES (MANDATORY):
- Your reply MUST stay between {min_words} and {max_words} words (target ~{target_words}).
- If the source chunk is dense, your script must be equally dense.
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
    hook_style: Optional[str] = None,
) -> str:
    """
    Espelhamento estrutural: densidade e paralelismo frase a frase com o original.
    min_words/max_words mantidos na assinatura por compatibilidade; a faixa vem do system.
    hook_style: quando fornecido, embute a instrução de gancho diretamente no user prompt.
    """
    _ = (min_words, max_words)
    idea = idea_description or "Não especificada."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Início do roteiro."
    )

    hook_block = ""
    if hook_style:
        hook_instr = HOOK_STYLE_INSTRUCTIONS.get("pt", {}).get(hook_style) or ""
        if hook_instr:
            hook_block = f"\nESTILO DE GANCHO ATIVO (RESPEITE OBRIGATORIAMENTE): {hook_instr}\n"

    return f"""### TAREFA DE EXECUÇÃO: ROTEIRO DE ALTA RETENÇÃO ###
NICHO: {niche} | SUBNICHO: {subniche}
TÓPICO: {topic}
IDEIA: {idea}
{hook_block}
REGRAS DE OURO (SEM EXCEÇÃO):
1. ZERO AVIAÇÃO: proibido usar metáforas de aviões, voos, pistas, combustível ou decolagens. Substitua por termos de ESTRATÉGIA, SISTEMAS ou EXECUÇÃO do nicho {niche}.
2. Para cada afirmação no original, gere uma afirmação equivalente no nicho {niche}.
3. Se o original usa um exemplo de 3 frases, crie um exemplo de 3 frases para {subniche}.
4. NÃO RESUMA. O original tem {orig_wc} palavras; seu texto deve ter ~{target_words} palavras.
5. Mantenha o fluxo do original, trocando objetos e cenários para o tema: {topic}.

---
TRANSCRIÇÃO ORIGINAL (ESTRUTURA A SER ESPELHADA):
{chunk_stripped}
---

CONTEXTO ANTERIOR (CONTINUE DAQUI):
{ctx_line}

RESPOSTA: Responda APENAS com o texto do roteiro final. Não fale com o usuário, não peça instruções. EXECUTE."""


def build_mirror_user_prompt_en(
    *,
    chunk_text: str,
    target_words: int,
    niche: str,
    subniche: str,
    topic: str,
    idea_description: Optional[str],
    context_tail: Optional[str],
    hook_style: Optional[str] = None,
) -> str:
    idea = idea_description or "Not specified."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Start of the script."
    )

    hook_block = ""
    if hook_style:
        hook_instr = HOOK_STYLE_INSTRUCTIONS.get("en", {}).get(hook_style) or ""
        if hook_instr:
            hook_block = f"\nACTIVE HOOK STYLE (MANDATORY): {hook_instr}\n"

    return f"""### EXECUTION TASK: HIGH-RETENTION SCRIPT ###
NICHE: {niche} | SUBNICHE: {subniche}
TOPIC: {topic}
IDEA: {idea}
{hook_block}
GOLDEN RULES (NO EXCEPTIONS):
1. ZERO AVIATION: forbidden to use metaphors of planes, flights, runways, fuel, or take-offs. Replace with STRATEGY, SYSTEMS, or EXECUTION terms from the {niche} niche.
2. For each claim in the source, produce an equivalent claim in niche {niche}.
3. If the source uses a 3-sentence example, write a 3-sentence example for {subniche}.
4. DO NOT SUMMARIZE. The source has {orig_wc} words; your output must be ~{target_words} words.
5. Keep the source's flow; only swap objects and scenarios to the theme: {topic}.

---
ORIGINAL TRANSCRIPT (STRUCTURE TO MIRROR):
{chunk_stripped}
---

PRIOR CONTEXT (CONTINUE FROM HERE):
{ctx_line}

RESPONSE: Output ONLY the final script text. Do not talk to the user, do not ask for instructions. EXECUTE."""


MIRROR_SYSTEM_PROMPT_ES = """### SYSTEM: TUBEQUANT MIRRORING ENGINE ###
ROL: Eres el Guionista Ejecutivo. Tu ÚNICA salida es el texto del guion final.
NUNCA respondas con meta-comentarios, advertencias, preguntas o frases como "Estoy listo para...".
NUNCA pidas instrucciones adicionales. Cuando recibas el briefing, EJECUTA el guion de inmediato.

IDIOMA Y ESTILO:
- Español latinoamericano neutro, claro y directo.
- Tono Cold Reading: franqueza brutal, cero relleno, sin frases motivacionales genéricas.
- PROHIBIDO: "Hola", "Bienvenido", "En el vídeo de hoy", "Estoy listo para transformar...".

ADHERENCIA AL NICHO (OBLIGATORIO):
- Nicho: {niche} / {subniche}. Ejemplos, analogías e historias DEBEN encajar en ese nicho.
- PROHIBIDO (salvo que el nicho sea explícitamente aviación/aeronáutica): aviones, pilotos, hangares, pistas, cabina, altitud, plan de vuelo, jets, hélice, combustible de avión, despegue.
- No cambies de industria solo para rellenar.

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
    hook_style: Optional[str] = None,
) -> str:
    idea = idea_description or "No especificada."
    chunk_stripped = chunk_text.strip()
    orig_wc = len(chunk_stripped.split())
    ctx_line = (
        context_tail.strip()
        if context_tail and context_tail.strip()
        else "Inicio del guion."
    )

    hook_block = ""
    if hook_style:
        hook_instr = HOOK_STYLE_INSTRUCTIONS.get("es", {}).get(hook_style) or ""
        if hook_instr:
            hook_block = f"\nESTILO DE GANCHO ACTIVO (OBLIGATORIO): {hook_instr}\n"

    return f"""### TAREA DE EJECUCIÓN: GUION DE ALTA RETENCIÓN ###
NICHO: {niche} | SUBNICHO: {subniche}
TEMA: {topic}
IDEA: {idea}
{hook_block}
REGLAS DE ORO (SIN EXCEPCIÓN):
1. CERO AVIACIÓN: prohibido usar metáforas de aviones, vuelos, pistas, combustible o despegues. Reemplaza por términos de ESTRATEGIA, SISTEMAS o EJECUCIÓN del nicho {niche}.
2. Por cada afirmación del original, genera una equivalente en el nicho {niche}.
3. Si el original usa un ejemplo de 3 frases, crea un ejemplo de 3 frases para {subniche}.
4. NO RESUMAS. El original tiene {orig_wc} palabras; tu texto debe tener ~{target_words} palabras.
5. Mantén el hilo del original; solo cambia objetos y escenarios al tema: {topic}.

---
TRANSCRIPCIÓN ORIGINAL (ESTRUCTURA A ESPEJAR):
{chunk_stripped}
---

CONTEXTO PREVIO (CONTINÚA DESDE AQUÍ):
{ctx_line}

RESPUESTA: Escribe SOLO el texto del guion final. No hables con el usuario, no pidas instrucciones. EJECUTA."""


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
    Auditoria de higienização em duas camadas:

    Layer 1 (regex, zero custo): substitui diretamente termos de aviação conhecidos
    e frases de assistente. Rápido e gratuito.

    Layer 2 (LLM, temp=0.1): chamado APENAS se a layer 1 detectou problemas mas ainda
    restam ocorrências após as substituições (casos semânticos mais sutis).
    """
    # ── Layer 1: substituição direta por regex ──────────────────────────────
    script_l1, replacements = _regex_sanitize_script(script)
    if replacements:
        logger.info(
            "Auditoria Layer 1 (regex): %d substituições em %s. Detalhes: %s",
            len(replacements),
            niche,
            replacements,
        )

    # Verifica se ainda sobrou algum termo de aviação após a layer 1
    residual_match = _AVIATION_DETECTION_RE.search(script_l1)
    if not residual_match and not replacements:
        logger.debug("Auditoria: roteiro limpo, nenhum termo de aviação detectado.")
        return script_l1

    if residual_match:
        logger.warning(
            "Auditoria Layer 1 incompleta — termo residual detectado: '%s'. "
            "Acionando Layer 2 (LLM).",
            residual_match.group(0),
        )
    elif replacements:
        # Layer 1 limpou tudo — evita segunda chamada ao LLM
        logger.info("Auditoria Layer 1 resolveu todos os termos. Layer 2 não necessária.")
        return script_l1

    # ── Layer 2: LLM cirúrgico (só termos semânticos que sobreviveram ao regex) ──
    residual_terms = list({m.group(0) for m in _AVIATION_DETECTION_RE.finditer(script_l1)})
    if loc == "en":
        system_audit = (
            "You are a precision script editor. Fix ONLY the aviation-related terms listed below. "
            "Keep all data, numbers, hacks, and the script structure intact. "
            "Maintain Cold Reading tone. Reply with ONLY the corrected script text — no commentary."
        )
        user_audit = (
            f"### SCRIPT AUDIT — LAYER 2 ###\n"
            f"Niche: {niche}\n"
            f"Residual aviation terms still in the text: {', '.join(residual_terms)}\n\n"
            f"Replace each term with a concept from the {niche} niche "
            f"(strategy, execution, architecture, systems — whatever fits the context). "
            f"Do not alter numbers, hacks, or the overall structure.\n\n"
            f"SCRIPT TO FIX:\n---\n{script_l1}\n---\nCORRECTED SCRIPT:"
        )
    elif loc == "es":
        system_audit = (
            "Eres un editor de guiones de precisión. Corrige SOLO los términos de aviación listados. "
            "Conserva datos, números, hacks y estructura. Tono Cold Reading. "
            "Responde ÚNICAMENTE con el texto corregido."
        )
        user_audit = (
            f"### AUDITORÍA DE GUION — CAPA 2 ###\n"
            f"Nicho: {niche}\n"
            f"Términos de aviación residuales: {', '.join(residual_terms)}\n\n"
            f"Reemplaza cada término por un concepto del nicho {niche} "
            f"(estrategia, ejecución, arquitectura, sistemas — lo que encaje). "
            f"No alteres números, hacks ni estructura.\n\n"
            f"GUION A CORREGIR:\n---\n{script_l1}\n---\nGUIÓN CORREGIDO:"
        )
    else:
        system_audit = (
            "Você é um editor de roteiros de precisão. Corrija APENAS os termos de aviação listados. "
            "Mantenha dados, números, hacks e estrutura intactos. Tom Cold Reading. "
            "Responda SOMENTE com o texto corrigido."
        )
        user_audit = (
            f"### AUDITORIA DE ROTEIRO — CAMADA 2 ###\n"
            f"Nicho: {niche}\n"
            f"Termos de aviação residuais: {', '.join(residual_terms)}\n\n"
            f"Substitua cada termo por um conceito do nicho {niche} "
            f"(estratégia, execução, arquitetura, sistemas — o que fizer sentido no contexto). "
            f"Não altere números, hacks ou a estrutura.\n\n"
            f"ROTEIRO PARA CORREÇÃO:\n---\n{script_l1}\n---\nROTEIRO CORRIGIDO:"
        )

    try:
        result = call_llm(
            db=db,
            user_id=user_id,
            system_prompt=system_audit,
            user_prompt=user_audit,
            request_type="script_mirroring_audit",
            max_tokens=estimate_max_tokens_for_words(len(script_l1.split()) + 50),
            temperature=0.1,
            provider=provider,
            model=model,
        )
        fixed = (result.get("content") or "").strip()
        if fixed:
            logger.info("Auditoria Layer 2 (LLM): concluída com %d palavras.", len(fixed.split()))
            return _post_process_model_output(fixed, loc)
        logger.warning("Auditoria Layer 2: LLM retornou vazio; usando resultado da layer 1.")
        return script_l1
    except Exception as exc:  # noqa: BLE001
        logger.warning("Auditoria Layer 2 LLM falhou (%s); retornando resultado da layer 1.", exc)
        return script_l1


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

    # Temperatura dinâmica: cada estilo exige um nível diferente de criatividade/racionalidade
    temperature = TEMP_MAP.get(hook_style or "", _DEFAULT_TEMP) if is_first_chunk else _DEFAULT_TEMP

    if loc == "en":
        system = MIRROR_SYSTEM_PROMPT_EN.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
            niche=niche or "general",
            subniche=subniche or "general",
        )
        # Densidade 3-P injeted no system
        system += _DENSITY_RULE_EN.format(niche=niche or "general")
        user = build_mirror_user_prompt_en(
            chunk_text=chunk_text,
            target_words=tw,
            niche=niche or "general",
            subniche=subniche or "general",
            topic=topic or "video",
            idea_description=idea_description,
            context_tail=context_tail,
            hook_style=hook_style if is_first_chunk else None,
        )
    elif loc == "es":
        system = MIRROR_SYSTEM_PROMPT_ES.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
            niche=niche or "general",
            subniche=subniche or "general",
        )
        system += _DENSITY_RULE_ES.format(niche=niche or "general")
        user = build_mirror_user_prompt_es(
            chunk_text=chunk_text,
            target_words=tw,
            niche=niche or "general",
            subniche=subniche or "general",
            topic=topic or "vídeo",
            idea_description=idea_description,
            context_tail=context_tail,
            hook_style=hook_style if is_first_chunk else None,
        )
    else:
        system = MIRROR_SYSTEM_PROMPT.format(
            min_words=min_w,
            max_words=max_w,
            target_words=tw,
            niche=niche or "geral",
            subniche=subniche or "geral",
        )
        system += _DENSITY_RULE_PT.format(niche=niche or "geral")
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
            hook_style=hook_style if is_first_chunk else None,
        )

    # Injeção adicional de gancho no system (reforço duplo: system + user prompt)
    if is_first_chunk and hook_style:
        hook_instr = (
            HOOK_STYLE_INSTRUCTIONS.get(lang_key, {}).get(hook_style)
            or HOOK_STYLE_INSTRUCTIONS.get(lang_key, {}).get("beneficio")
        )
        if hook_instr:
            system = f"{system}\n\nREGRAS DE GANCHO (CRÍTICO — PRIORIDADE MÁXIMA):\n{hook_instr}"
            logger.debug("Hook style '%s' injetado no system + user (primeiro chunk). Temp: %.2f", hook_style, temperature)

    # Injeção de CTA (último chunk)
    if is_last_chunk and cta_style:
        cta_instr = CTA_STYLE_INSTRUCTIONS.get(lang_key, {}).get(cta_style)
        if cta_instr:
            system = f"{system}\n\n{cta_instr}"
            logger.debug("CTA style '%s' injetado no system prompt (último chunk).", cta_style)

    # Hindi/Urdu romanized (Hinglish) guard: force Latin-only script
    if _wants_latin_script(output_language):
        system = f"{system}\n\n{_romanized_guard_system(loc)}"

    mt = estimate_max_tokens_for_words(max_w)
    result = call_llm(
        db=db,
        user_id=user_id,
        system_prompt=system,
        user_prompt=user,
        max_tokens=mt,
        temperature=temperature,
        provider=provider,
        model=model,
    )
    raw = (result.get("content") or "").strip()
    # Hard guard: if LLM returned Devanagari/Arabic, retry once with stronger instruction
    if _wants_latin_script(output_language) and _contains_forbidden_non_latin_script(raw):
        logger.warning("model_chunk: forbidden script detected for %s — retrying with stronger romanization guard", output_language)
        system_retry = (
            f"{system}\n\nFINAL WARNING: Output must be LATIN characters only. "
            f"Do NOT output ANY Devanagari/Arabic/CJK/Hangul characters. If unsure, spell phonetically in Latin."
        )
        result = call_llm(
            db=db,
            user_id=user_id,
            system_prompt=system_retry,
            user_prompt=user,
            max_tokens=mt,
            temperature=max(0.25, temperature - 0.15),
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

    # Hindi/Urdu romanized (Hinglish) guard: force Latin-only script
    if _wants_latin_script(output_language):
        system = f"{system}\n\n{_romanized_guard_system(loc)}"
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
    if _wants_latin_script(output_language) and _contains_forbidden_non_latin_script(raw):
        logger.warning("expand_chunk: forbidden script detected for %s — retrying with stronger romanization guard", output_language)
        system_retry = (
            f"{system}\n\nFINAL WARNING: Output must be LATIN characters only. "
            f"Do NOT output ANY Devanagari/Arabic/CJK/Hangul characters. If unsure, spell phonetically in Latin."
        )
        result = call_llm(
            db=db,
            user_id=user_id,
            system_prompt=system_retry,
            user_prompt=user,
            request_type="script_mirroring_expand",
            max_tokens=mt,
            temperature=0.35,
            provider=provider,
            model=model,
        )
        raw = (result.get("content") or "").strip()
    return _post_process_model_output(raw, loc)
