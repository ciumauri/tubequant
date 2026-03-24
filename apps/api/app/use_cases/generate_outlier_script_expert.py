import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.outlier import OutlierPattern
from app.services.llm_gateway import LLMGateway

logger = logging.getLogger(__name__)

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

    def _pick_neutral_pattern(self, target_words: int) -> str:
        q = self.db.query(OutlierPattern).filter(
            OutlierPattern.word_count.between(int(target_words * 0.6), int(target_words * 1.4))
        )
        row = q.order_by(OutlierPattern.performance_score.desc()).first()
        if not row:
            row = self.db.query(OutlierPattern).order_by(OutlierPattern.performance_score.desc()).first()
        return row.structure_neutral if row else "{{GANCHO}} {{CONCEITO}} {{PROVA}} {{IMPACTO}} {{CTA}}"

    def _agent_prompt(self, key: str, fallback: str) -> str:
        return (
            ((self.cfg.get("agents") or {}).get(key) or {}).get("prompt")
            or fallback
        )

    def execute(
        self,
        *,
        topic: str,
        objective: str,
        user_niche: str,
        target_words: int = 2000,
        hook_style: str = "contra_intuitivo",
        state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        target_words = max(1900, min(2100, int(target_words)))
        mem: Dict[str, Any] = dict(state or {})
        mem.setdefault("topic", topic)
        mem.setdefault("objective", objective)
        mem.setdefault("user_niche", user_niche)
        mem.setdefault("sections_completed", {})

        neutral_pattern = self._pick_neutral_pattern(target_words)
        mem["neutral_pattern_preview"] = neutral_pattern[:240]

        # Step 1: outlier
        if not mem.get("outlier"):
            p = self._agent_prompt(
                "outlier_agent",
                "Gere um outlier forte (estatística ou fato raro) para o tema: {topic}.",
            )
            mem["outlier"] = self.llm.ask(
                p.format(topic=topic),
                temperature=0.45,
            )

        # Step 2: títulos
        if not mem.get("titles"):
            p = self._agent_prompt(
                "title_agent",
                "Crie 5 títulos baseados neste outlier: {outlier}.",
            )
            titles_raw = self.llm.ask(p.format(outlier=mem["outlier"]), temperature=0.65)
            mem["titles"] = _first_non_empty_lines(titles_raw, 5)
            mem["title"] = (mem["titles"][0] if mem["titles"] else f"{topic}: o outlier que ninguém esperava")

        # Step 3: hook
        if not mem.get("hook"):
            p = self._agent_prompt(
                "hook_agent",
                "Crie um gancho de no máximo 3 frases. Regras: Criar curiosidade, introduzir tensão, não explicar demais.",
            )
            hook_prompt = (
                f"{p}\n\nTítulo: {mem['title']}\nOutlier central: {mem['outlier']}\n"
                f"Estilo de gancho: {hook_style}\nTom: dramático, cold reading."
            )
            mem["hook"] = self.llm.ask(hook_prompt, temperature=0.55)

        # Step 4: outline
        if not mem.get("outline"):
            p = self._agent_prompt(
                "outline_agent",
                "Crie o outline completo usando: 1) Hook, 2) Contexto, 3) Introdução do Outlier, 4) Escalada de Tensão, 5) Ponto de Virada, 6) Lição, 7) Conclusão, 8) CTA.",
            )
            outline_raw = self.llm.ask(
                f"{p}\n\nTema: {topic}\nOutlier: {mem['outlier']}\nObjetivo: {objective}",
                temperature=0.35,
            )
            parsed = _first_non_empty_lines(outline_raw, 8)
            mem["outline"] = parsed if len(parsed) >= 6 else DEFAULT_OUTLINE

        # Step 5: geração por seções (anti-drift com âncoras)
        completed: Dict[str, str] = mem.get("sections_completed", {})
        used_ideas: List[str] = mem.get("used_ideas", [])
        section_order = DEFAULT_OUTLINE
        script_agent_prompt = self._agent_prompt(
            "script_agent",
            (
                "ESCREVA A SEÇÃO: {section_name}\nOUTLIER CENTRAL: {outlier}\nTEMA: {topic}\n"
                "OBJETIVO: {objective}\nREGRAS: Use o padrão neutro {neutral_pattern}. "
                "Não repita ideias: {used_ideas}. Mantenha tom dramático e tensão no final."
            ),
        )
        for section_name in section_order:
            key = section_name.lower().replace(" ", "_")
            if completed.get(key):
                continue
            sec_words = int(target_words * SECTION_WEIGHTS.get(section_name, 0.125))
            sec_words = max(110, sec_words)
            anchors = (
                f"OUTLIER CENTRAL: {mem['outlier']}\n"
                f"TEMA: {topic}\n"
                f"OBJETIVO: {objective}\n"
                f"TÍTULO: {mem['title']}\n"
                f"HOOK BASE: {mem['hook']}\n"
            )
            prompt = (
                script_agent_prompt.format(
                    section_name=section_name,
                    outlier=mem["outlier"],
                    topic=topic,
                    objective=objective,
                    neutral_pattern=neutral_pattern[:600],
                    used_ideas=" | ".join(used_ideas[-10:]) if used_ideas else "nenhuma",
                )
                + "\n\n"
                + anchors
                + f"\nPalavras alvo desta seção: {sec_words}.\n"
                + "Termine a seção com tensão narrativa. Não use saudações."
            )
            section_text = self.llm.ask(prompt, temperature=0.45)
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
            if not s.endswith(("?", "...", "—")) and "mas" not in s.lower()[-120:]:
                section_tension_failures.append(key)
        validation = {
            "word_count_ok": 1900 <= wc <= 2100,
            "word_count": wc,
            "outlier_in_first_20_percent": outlier_first_20,
            "missing_tension_sections": section_tension_failures,
            "repetition_guard_used_ideas_count": len(mem["used_ideas"]),
        }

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
                },
                ensure_ascii=False,
            ),
        }
