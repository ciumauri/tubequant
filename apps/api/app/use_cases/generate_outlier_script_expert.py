import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.services.llm_gateway import LLMGateway

logger = logging.getLogger(__name__)

# Ritmo genérico — NÃO puxar molde do banco (evita vazamento de vocabulário de outro setor).
NEUTRAL_RHYTHM_STUB = (
    "Molde só de ritmo: gancho com tensão → contexto do problema → revelar o outlier com dado → "
    "escalar o custo de errar → virada → lição acionável → CTA. "
    "Todo exemplo concreto (nomes, profissões, produtos) deve ser exclusivamente do NICHO do usuário."
)

NEUTRAL_RHYTHM_STUB_EN = (
    "Rhythm only: tension hook → problem context → reveal the outlier with data → "
    "escalate the cost of being wrong → turning point → actionable lesson → CTA. "
    "Every concrete example (names, jobs, products) must belong ONLY to the user's niche."
)

NEUTRAL_RHYTHM_STUB_ES = (
    "Solo ritmo: gancho con tensión → contexto del problema → revelar el outlier con dato → "
    "escalar el coste de equivocarse → giro → lección accionable → CTA. "
    "Todo ejemplo concreto debe pertenecer SOLO al nicho del usuario."
)

# Nomes de secção no user prompt (evita PT no meio de roteiro EN). Chaves internas continuam DEFAULT_OUTLINE.
_SECTION_DISPLAY_EN: Dict[str, str] = {
    "Hook": "Hook",
    "Contexto": "Context",
    "Introdução do Outlier": "Outlier introduction",
    "Escalada de Tensão": "Tension escalation",
    "Ponto de Virada": "Turning point",
    "Lição": "Lesson",
    "Conclusão": "Conclusion",
    "CTA": "CTA",
}

_SECTION_DISPLAY_ES: Dict[str, str] = {
    "Hook": "Gancho",
    "Contexto": "Contexto",
    "Introdução do Outlier": "Introducción del outlier",
    "Escalada de Tensão": "Escalada de tensión",
    "Ponto de Virada": "Punto de inflexión",
    "Lição": "Lección",
    "Conclusão": "Conclusión",
    "CTA": "CTA",
}

_AGENT_PROMPTS_EN: Dict[str, str] = {
    "outlier_agent": "Generate one strong outlier (a statistic or rare fact) for the topic: {topic}.",
    "title_agent": "Write 5 clickable YouTube titles based on this outlier: {outlier}.",
    "hook_agent": (
        "Write a hook of at most 3 sentences. Rules: build curiosity, create tension, do not over-explain."
    ),
    "outline_agent": (
        "Write a complete outline as exactly 8 lines (English only), one section name per line, in this order:\n"
        "Hook\nContext\nOutlier introduction\nTension escalation\nTurning point\nLesson\nConclusion\nCTA"
    ),
    "script_agent": (
        "WRITE THE SECTION: {section_name}\n"
        "CENTRAL OUTLIER: {outlier}\n"
        "TOPIC: {topic}\n"
        "OBJECTIVE: {objective}\n"
        "RULES: Follow this neutral rhythm pattern: {neutral_pattern}. Do not repeat ideas: {used_ideas}. "
        "Keep a dramatic tone and end the section with narrative tension."
    ),
}

_AGENT_PROMPTS_ES: Dict[str, str] = {
    "outlier_agent": "Genera un outlier fuerte (estadística o hecho raro) para el tema: {topic}.",
    "title_agent": "Crea 5 títulos clicables basados en este outlier: {outlier}.",
    "hook_agent": (
        "Crea un gancho de máximo 3 frases. Reglas: curiosidad, tensión, sin explicar de más."
    ),
    "outline_agent": (
        "Escribe el outline completo en exactamente 8 líneas (solo español), un nombre de sección por línea, "
        "en este orden:\n"
        "Gancho\nContexto\nIntroducción del outlier\nEscalada de tensión\nPunto de inflexión\nLección\n"
        "Conclusión\nCTA"
    ),
    "script_agent": (
        "ESCRIBE LA SECCIÓN: {section_name}\n"
        "OUTLIER CENTRAL: {outlier}\n"
        "TEMA: {topic}\n"
        "OBJETIVO: {objective}\n"
        "REGLAS: Usa el patrón neutro {neutral_pattern}. No repitas ideas: {used_ideas}. "
        "Mantén tono dramático y tensión al final."
    ),
}

_AGENT_PROMPTS_PT: Dict[str, str] = {
    "outlier_agent": "Gere um outlier forte (estatística ou fato raro) para o tema: {topic}.",
    "title_agent": "Crie 5 títulos baseados neste outlier: {outlier}.",
    "hook_agent": (
        "Crie um gancho de no máximo 3 frases. Regras: Criar curiosidade, introduzir tensão, não explicar demais."
    ),
    "outline_agent": (
        "Crie o outline completo usando: 1) Hook, 2) Contexto, 3) Introdução do Outlier, 4) Escalada de Tensão, "
        "5) Ponto de Virada, 6) Lição, 7) Conclusão, 8) CTA."
    ),
    "script_agent": (
        "ESCREVA A SEÇÃO: {section_name}\n"
        "OUTLIER CENTRAL: {outlier}\n"
        "TEMA: {topic}\n"
        "OBJETIVO: {objective}\n"
        "REGRAS: Use o padrão neutro {neutral_pattern}. Não repita ideias: {used_ideas}. "
        "Mantenha tom dramático e tensão no final."
    ),
}


def _lang_bucket(language: str) -> str:
    l = (language or "pt-br").lower()
    if l.startswith("en"):
        return "en"
    if l.startswith("es"):
        return "es"
    return "pt"


def _neutral_stub_for(language: str) -> str:
    b = _lang_bucket(language)
    if b == "en":
        return NEUTRAL_RHYTHM_STUB_EN
    if b == "es":
        return NEUTRAL_RHYTHM_STUB_ES
    return NEUTRAL_RHYTHM_STUB


def _section_display_for_prompt(section_name: str, language: str) -> str:
    b = _lang_bucket(language)
    if b == "en":
        return _SECTION_DISPLAY_EN.get(section_name, section_name)
    if b == "es":
        return _SECTION_DISPLAY_ES.get(section_name, section_name)
    return section_name


def _section_anchors(mem: Dict[str, Any], topic: str, objective: str, language: str) -> str:
    b = _lang_bucket(language)
    if b == "en":
        return (
            f"CENTRAL OUTLIER: {mem['outlier']}\n"
            f"TOPIC: {topic}\n"
            f"OBJECTIVE: {objective}\n"
            f"TITLE: {mem['title']}\n"
            f"BASE HOOK: {mem['hook']}\n"
        )
    if b == "es":
        return (
            f"OUTLIER CENTRAL: {mem['outlier']}\n"
            f"TEMA: {topic}\n"
            f"OBJETIVO: {objective}\n"
            f"TÍTULO: {mem['title']}\n"
            f"GANCHO BASE: {mem['hook']}\n"
        )
    return (
        f"OUTLIER CENTRAL: {mem['outlier']}\n"
        f"TEMA: {topic}\n"
        f"OBJETIVO: {objective}\n"
        f"TÍTULO: {mem['title']}\n"
        f"HOOK BASE: {mem['hook']}\n"
    )


def _section_footer(sec_words: int, language: str) -> str:
    b = _lang_bucket(language)
    if b == "en":
        return (
            f"\nTarget words for this section: {sec_words}.\n"
            "End the section with narrative tension. No greetings."
        )
    if b == "es":
        return (
            f"\nPalabras objetivo de esta sección: {sec_words}.\n"
            "Termina con tensión narrativa. Sin saludos."
        )
    return (
        f"\nPalavras alvo desta seção: {sec_words}.\n"
        "Termine a seção com tensão narrativa. Não use saudações."
    )


def _used_ideas_empty_label(language: str) -> str:
    b = _lang_bucket(language)
    if b == "en":
        return "none"
    if b == "es":
        return "ninguna"
    return "nenhuma"


def _has_tension_tail(text: str, language: str) -> bool:
    """Heurística leve: final com cliffhanger OU conector de contraste no final do parágrafo."""
    s = (text or "").strip()
    if not s:
        return False
    tail = s[-120:].lower()
    if s.endswith(("?", "...", "—")):
        return True
    b = _lang_bucket(language)
    if b == "en":
        return " but " in f" {tail} " or tail.rstrip().endswith(" but")
    if b == "es":
        return " pero " in f" {tail} " or tail.rstrip().endswith(" pero")
    return "mas " in tail or " mas " in f" {tail} "


def expert_script_to_four_markers(expert: Dict[str, Any]) -> str:
    """Converte seções do expert nos 4 marcadores esperados pelo Meu Lançamento / UI."""
    sec = expert.get("sections") or {}

    def _blk(*keys: str) -> str:
        parts = [(sec.get(k) or "").strip() for k in keys]
        return "\n\n".join(p for p in parts if p).strip()

    gancho = _blk("hook")
    dev = _blk("contexto", "introdução_do_outlier")
    cont = _blk("escalada_de_tensão", "ponto_de_virada", "lição")
    fech = _blk("conclusão", "cta")
    return (
        f"[GANCHO]\n{gancho}\n\n[DESENVOLVIMENTO]\n{dev}\n\n"
        f"[CONTEÚDO PRINCIPAL]\n{cont}\n\n[FECHAMENTO]\n{fech}\n"
    ).strip()

DEFAULT_OUTLINE = [
    "Hook",
    "Contexto",
    "Introdução do Outlier",
    "Escalada de Tensão",
    "Ponto de Virada",
    "Lição",
    "Conclusão",
    "CTA",
]

SECTION_WEIGHTS = {
    "Hook": 0.05,
    "Contexto": 0.14,
    "Introdução do Outlier": 0.14,
    "Escalada de Tensão": 0.19,
    "Ponto de Virada": 0.17,
    "Lição": 0.15,
    "Conclusão": 0.10,
    "CTA": 0.06,
}


def _safe_load_prompts_config() -> Dict[str, Any]:
    cfg_path = Path(__file__).resolve().parents[1] / "config" / "prompts_config.yml"
    if not cfg_path.exists():
        return {"global_settings": {}, "agents": {}}
    try:
        import yaml  # type: ignore

        with cfg_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception as exc:
        logger.warning("Falha ao carregar prompts_config.yml: %s", exc)
        return {"global_settings": {}, "agents": {}}


def _first_non_empty_lines(text: str, limit: int = 5) -> List[str]:
    lines: List[str] = []
    for raw in (text or "").splitlines():
        s = raw.strip().lstrip("-").strip()
        if s:
            lines.append(s)
        if len(lines) >= limit:
            break
    return lines


def _extract_ideas(text: str, max_items: int = 6) -> List[str]:
    parts = re.split(r"[.!?;\n]", text or "")
    ideas: List[str] = []
    for p in parts:
        s = re.sub(r"\s+", " ", p).strip()
        if len(s) >= 30:
            ideas.append(s[:120])
        if len(ideas) >= max_items:
            break
    return ideas


class GenerateOutlierScriptExpertUseCase:
    """Pipeline Expert: outlier -> títulos -> hook -> outline -> seções -> validação."""

    def __init__(self, db: Session, user_id: str, llm_gateway: Optional[LLMGateway] = None):
        self.db = db
        self.user_id = user_id
        self.llm = llm_gateway or LLMGateway(db=db, user_id=user_id)
        self.cfg = _safe_load_prompts_config()

    def _agent_prompt(self, key: str, language: str) -> str:
        yaml_prompt = ((self.cfg.get("agents") or {}).get(key) or {}).get("prompt")
        if yaml_prompt:
            return yaml_prompt
        b = _lang_bucket(language)
        if b == "en":
            return _AGENT_PROMPTS_EN[key]
        if b == "es":
            return _AGENT_PROMPTS_ES[key]
        return _AGENT_PROMPTS_PT[key]

    def _prefix_llm(self, user_niche: str, language: str) -> str:
        lang = (language or "pt-br").lower()
        if lang.startswith("en"):
            lang_line = (
                "OUTPUT LANGUAGE: English (US) only for the entire response. "
                "No Portuguese. No Spanish. Do not mix languages.\n\n"
            )
            lock = (
                f"NICHE LOCK (MANDATORY): Every example, job, product, metaphor MUST fit ONLY: {user_niche}. "
                "FORBIDDEN unless the niche text explicitly names that industry: aviation, aircraft, pilots, airlines, "
                "film studios, aerial cinematography, documentaries, festivals, camera rigs unrelated to the niche. "
                "Never import the subject domain of a reference video title into your examples.\n\n"
            )
        elif lang.startswith("es"):
            lang_line = (
                "IDIOMA DE SALIDA: español solamente en toda la respuesta. "
                "Sin portugués ni inglés. No mezcles idiomas.\n\n"
            )
            lock = (
                f"NICHO (OBLIGATORIO): ejemplos y metáforas SOLO en: {user_niche}. "
                "PROHIBIDO salvo que el nicho lo diga: aviación, cine/aéreo, festivales, estudios, drones narrativos fuera del nicho.\n\n"
            )
        elif lang.startswith("pt-pt") or lang == "pt-pt":
            lang_line = (
                "IDIOMA DE SAÍDA: português europeu (Portugal) apenas em toda a resposta. "
                "Sem inglês nem espanhol. Não misture variantes (evita vocabulário típico só do Brasil se o texto for PT-PT).\n\n"
            )
            lock = (
                f"ADERÊNCIA AO NICHO (OBRIGATÓRIO): exemplos, profissões, produtos e metáforas APENAS em: {user_niche}. "
                "PROIBIDO salvo o nicho mencionar explicitamente: aviação, aviões, pilotos, cinema/Hollywood, gravação aérea, "
                "festivais de filme fora do nicho. Não traga o tema de um vídeo de referência para os exemplos.\n\n"
            )
        else:
            lang_line = (
                "IDIOMA DE SAÍDA: português do Brasil (PT-BR) apenas em toda a resposta. "
                "Sem inglês nem espanhol. Não misture idiomas.\n\n"
            )
            lock = (
                f"ADERÊNCIA AO NICHO (OBRIGATÓRIO): exemplos, profissões, produtos e metáforas APENAS em: {user_niche}. "
                "PROIBIDO salvo o nicho mencionar explicitamente: aviação, aviões, pilotos, cinema/Hollywood, gravação aérea, "
                "festivais de filme fora do nicho. Não traga o tema de um vídeo de referência para os exemplos.\n\n"
            )
        return lang_line + lock

    def _expert_system_instruction(self, user_niche: str, language: str) -> str:
        """
        Contrato fixo por nicho/idioma + reforço de turno único.
        Deve ir no system_instruction da API (Gemini/OpenAI/Groq), não misturado no user prompt.
        """
        lang = (language or "pt-br").lower()
        base = self._prefix_llm(user_niche, language).strip()
        if lang.startswith("en"):
            footer = (
                "### SESSION CONTRACT (STATELESS) ###\n"
                "- This HTTP request has no prior turns. Obey ONLY the user message in this call.\n"
                "- Output exactly what is asked—no greetings, no meta-commentary, no asking for more input.\n"
                "- Do not leak vocabulary from unrelated domains; stay inside the niche lock above.\n"
                "- You are not a chat companion; you are a batch executor.\n"
                "### MONOLANGUAGE — CRITICAL ###\n"
                "- Every word of your reply must be English (US).\n"
                "- Never insert Portuguese or Spanish sentences, headings, labels, or stage directions."
            )
        elif lang.startswith("es"):
            footer = (
                "### CONTRATO DE SESIÓN (SIN ESTADO) ###\n"
                "- Esta petición no tiene historial. Obedece SOLO el mensaje de usuario de esta llamada.\n"
                "- Entrega exactamente lo pedido: sin saludos, sin meta-comentarios, sin pedir más datos.\n"
                "- No filtres léxico de otros dominios; quédate en el nicho fijado arriba.\n"
                "- No eres un chat social; eres un ejecutor por lotes.\n"
                "### UN SOLO IDIOMA — CRÍTICO ###\n"
                "- Toda la respuesta debe estar en español.\n"
                "- No insertes frases, encabezados ni rótulos en portugués o inglés."
            )
        elif lang.startswith("pt-pt") or lang == "pt-pt":
            footer = (
                "### CONTRATO DE SESSÃO (SEM ESTADO) ###\n"
                "- Esta chamada não tem histórico de chat. Siga APENAS a mensagem de utilizador deste pedido.\n"
                "- Entregue exatamente o que pede: sem saudações, sem meta-comentários, sem pedir mais dados.\n"
                "- Não use vocabulário de outro setor; mantenha o nicho fixado acima.\n"
                "### UM SÓ IDIOMA — CRÍTICO ###\n"
                "- Toda a resposta deve estar em português de Portugal.\n"
                "- Não insira frases ou rótulos em inglês ou espanhol."
            )
        else:
            footer = (
                "### CONTRATO DE SESSÃO (SEM ESTADO) ###\n"
                "- Esta chamada não tem histórico de chat. Siga APENAS a mensagem de usuário deste request.\n"
                "- Entregue exatamente o que ela pede: sem saudações, sem meta-comentário, sem pedir mais dados.\n"
                "- Não vaze vocabulário de outro setor; fique no nicho fixado acima.\n"
                "- Você não é um chat social; é um executor em lote.\n"
                "### UM SÓ IDIOMA — CRÍTICO ###\n"
                "- Toda a resposta deve estar em português do Brasil.\n"
                "- Não insira frases, títulos de seção ou rótulos em inglês ou espanhol."
            )
        return f"{base}\n{footer}".strip()

    def execute(
        self,
        *,
        topic: str,
        objective: str,
        user_niche: str,
        target_words: int = 2000,
        hook_style: str = "contra_intuitivo",
        language: str = "pt-br",
        state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        target_words = max(1900, min(2100, int(target_words)))
        mem: Dict[str, Any] = dict(state or {})
        mem.setdefault("topic", topic)
        mem.setdefault("objective", objective)
        mem.setdefault("user_niche", user_niche)
        mem.setdefault("sections_completed", {})

        lang_b = _lang_bucket(language)
        neutral_pattern = _neutral_stub_for(language)
        mem["neutral_pattern_preview"] = neutral_pattern[:240]
        system_ix = self._expert_system_instruction(user_niche, language)

        # Step 1: outlier
        if not mem.get("outlier"):
            p = self._agent_prompt("outlier_agent", language)
            mem["outlier"] = self.llm.ask(
                p.format(topic=topic),
                temperature=0.45,
                system_instruction=system_ix,
            )

        # Step 2: títulos
        if not mem.get("titles"):
            p = self._agent_prompt("title_agent", language)
            titles_raw = self.llm.ask(
                p.format(outlier=mem["outlier"]),
                temperature=0.65,
                system_instruction=system_ix,
            )
            mem["titles"] = _first_non_empty_lines(titles_raw, 5)
            if mem["titles"]:
                mem["title"] = mem["titles"][0]
            elif lang_b == "en":
                mem["title"] = f"{topic}: the outlier almost no one saw coming"
            elif lang_b == "es":
                mem["title"] = f"{topic}: el outlier que nadie esperaba"
            else:
                mem["title"] = f"{topic}: o outlier que ninguém esperava"

        # Step 3: hook
        if not mem.get("hook"):
            p = self._agent_prompt("hook_agent", language)
            if lang_b == "en":
                hook_prompt = (
                    f"{p}\n\nTitle: {mem['title']}\nCentral outlier: {mem['outlier']}\n"
                    f"Hook style: {hook_style}\nTone: dramatic, cold reading."
                )
            elif lang_b == "es":
                hook_prompt = (
                    f"{p}\n\nTítulo: {mem['title']}\nOutlier central: {mem['outlier']}\n"
                    f"Estilo de gancho: {hook_style}\nTono: dramático, cold reading."
                )
            else:
                hook_prompt = (
                    f"{p}\n\nTítulo: {mem['title']}\nOutlier central: {mem['outlier']}\n"
                    f"Estilo de gancho: {hook_style}\nTom: dramático, cold reading."
                )
            mem["hook"] = self.llm.ask(
                hook_prompt,
                temperature=0.55,
                system_instruction=system_ix,
            )

        # Step 4: outline
        if not mem.get("outline"):
            p = self._agent_prompt("outline_agent", language)
            if lang_b == "en":
                outline_extra = f"\n\nTopic: {topic}\nOutlier: {mem['outlier']}\nObjective: {objective}"
            elif lang_b == "es":
                outline_extra = f"\n\nTema: {topic}\nOutlier: {mem['outlier']}\nObjetivo: {objective}"
            else:
                outline_extra = f"\n\nTema: {topic}\nOutlier: {mem['outlier']}\nObjetivo: {objective}"
            outline_raw = self.llm.ask(
                f"{p}{outline_extra}",
                temperature=0.35,
                system_instruction=system_ix,
            )
            parsed = _first_non_empty_lines(outline_raw, 8)
            mem["outline"] = parsed if len(parsed) >= 6 else DEFAULT_OUTLINE

        # Step 5: geração por seções (anti-drift com âncoras)
        completed: Dict[str, str] = mem.get("sections_completed", {})
        used_ideas: List[str] = mem.get("used_ideas", [])
        section_order = DEFAULT_OUTLINE
        script_agent_prompt = self._agent_prompt("script_agent", language)
        for section_name in section_order:
            key = section_name.lower().replace(" ", "_")
            if completed.get(key):
                continue
            sec_words = int(target_words * SECTION_WEIGHTS.get(section_name, 0.125))
            sec_words = max(110, sec_words)
            section_display = _section_display_for_prompt(section_name, language)
            anchors = _section_anchors(mem, topic, objective, language)
            used_label = (
                " | ".join(used_ideas[-10:]) if used_ideas else _used_ideas_empty_label(language)
            )
            prompt = (
                script_agent_prompt.format(
                    section_name=section_display,
                    outlier=mem["outlier"],
                    topic=topic,
                    objective=objective,
                    neutral_pattern=neutral_pattern[:600],
                    used_ideas=used_label,
                )
                + "\n\n"
                + anchors
                + _section_footer(sec_words, language)
            )
            section_text = self.llm.ask(
                prompt,
                temperature=0.45,
                system_instruction=system_ix,
            )
            completed[key] = section_text.strip()
            used_ideas.extend(_extract_ideas(section_text))

        mem["sections_completed"] = completed
        mem["used_ideas"] = used_ideas[-30:]

        ordered_keys = [s.lower().replace(" ", "_") for s in section_order]
        script = "\n\n".join([completed.get(k, "") for k in ordered_keys if completed.get(k)])
        wc = len(script.split())

        # Step 6: validação automatizada
        outlier_pos = script.lower().find(str(mem["outlier"]).lower()[:22].strip().lower()) if mem.get("outlier") else -1
        outlier_first_20 = outlier_pos != -1 and outlier_pos <= int(len(script) * 0.2)
        section_tension_failures = []
        for key in ordered_keys:
            s = (completed.get(key) or "").strip()
            if not s:
                continue
            if not _has_tension_tail(s, language):
                section_tension_failures.append(key)
        validation = {
            "word_count_ok": 1900 <= wc <= 2100,
            "word_count": wc,
            "outlier_in_first_20_percent": outlier_first_20,
            "missing_tension_sections": section_tension_failures,
            "repetition_guard_used_ideas_count": len(mem["used_ideas"]),
        }

        llm_snap = dict(getattr(self.llm, "last_byok_meta", {}) or {})

        return {
            "status": "success",
            "script": script,
            "word_count": wc,
            "topic": topic,
            "outlier": mem.get("outlier"),
            "title": mem.get("title"),
            "titles": mem.get("titles", []),
            "hook": mem.get("hook"),
            "outline": mem.get("outline", DEFAULT_OUTLINE),
            "sections": completed,
            "validation": validation,
            "state": {
                "topic": topic,
                "outlier": mem.get("outlier"),
                "title": mem.get("title"),
                "hook": mem.get("hook"),
                "outline": mem.get("outline", DEFAULT_OUTLINE),
                "sections_completed": completed,
                "used_ideas": mem.get("used_ideas", []),
                "objective": objective,
                "user_niche": user_niche,
                "language": language,
            },
            "state_json": json.dumps(
                {
                    "topic": topic,
                    "outlier": mem.get("outlier"),
                    "title": mem.get("title"),
                    "hook": mem.get("hook"),
                    "outline": mem.get("outline", DEFAULT_OUTLINE),
                    "sections_completed": completed,
                    "objective": objective,
                    "user_niche": user_niche,
                    "language": language,
                },
                ensure_ascii=False,
            ),
            "llm_byok_last": llm_snap,
        }
