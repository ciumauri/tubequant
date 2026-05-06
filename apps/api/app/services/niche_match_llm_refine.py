"""Refinamento LLM do match de nicho (compartilhado entre API e bootstrap de lançamento)."""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.services.niche_match_signals import rank_niche_candidates_from_signals


def refine_niche_match_with_llm(
    db: Session,
    user_id: str,
    *,
    channel_title: str,
    channel_description: str = "",
    topic_categories: Optional[list[str]] = None,
    pillar_labels: list[str],
    sample_titles: list[str],
    sample_descriptions: Optional[list[str]] = None,
    extra_primary_labels: Optional[list[str]] = None,
    out: dict[str, Any],
    candidate_limit: int = 18,
    prefer_llm: bool = False,
) -> tuple[dict[str, Any], bool]:
    """
    Se a confiança lexical for baixa ou prefer_llm (ex.: criação a partir de canal), pede ao LLM
    para escolher entre candidatos já ranqueados (catálogo fechado).
    """
    topic_categories = topic_categories or []
    sample_descriptions = sample_descriptions or []

    conf = float(out.get("confidence") or 0.0)
    needs_refine = (
        out.get("matched_by") == "opportunity_fallback"
        or conf < 0.72
        or bool(prefer_llm)
    )
    if not needs_refine:
        return out, False

    candidates = rank_niche_candidates_from_signals(
        db,
        channel_title=(channel_title or "").strip(),
        channel_description=(channel_description or "").strip(),
        topic_categories=[(x or "").strip() for x in topic_categories if (x or "").strip()],
        pillar_labels=[(x or "").strip() for x in pillar_labels if (x or "").strip()],
        sample_titles=[(x or "").strip() for x in sample_titles if (x or "").strip()],
        sample_descriptions=[(x or "").strip() for x in sample_descriptions if (x or "").strip()],
        limit=candidate_limit,
        extra_primary_labels=extra_primary_labels,
    )
    if not candidates:
        return out, False

    from app.api.llm import get_llm_service

    cand_lines: list[str] = []
    for c in candidates:
        label = c["niche_name"]
        if c.get("subniche_id") and c.get("subniche_name"):
            label = f'{c["niche_name"]} › {c["subniche_name"]}'
        cand_lines.append(f'- niche_id={c["niche_id"]} subniche_id={c.get("subniche_id")} :: {label}')

    topics_line = [(x or "").strip() for x in topic_categories if (x or "").strip()]
    prompt = (
        "You classify a YouTube channel into ONE option from the closed candidate list below.\n"
        "Use ALL evidence: channel title, description, YouTube topic categories (Wikipedia URLs), "
        "content pillars, and sample video titles. Prefer literal topic categories when they clearly "
        "indicate sports, gaming, music, etc. Do not pick Psychology or self-help if the channel is "
        "clearly sports or general entertainment unless no better candidate exists.\n"
        "If none fit perfectly, pick the CLOSEST candidate (do not invent IDs).\n\n"
        f"Channel title: {(channel_title or '').strip()}\n"
        f"Channel description: {(channel_description or '').strip()[:1200]}\n"
        f"Topic categories: {topics_line}\n"
        f"Pillars: {[(x or '').strip() for x in pillar_labels if (x or '').strip()]}\n"
        f"Sample video titles: {[(x or '').strip() for x in sample_titles if (x or '').strip()][:25]}\n\n"
        "Candidates:\n"
        + "\n".join(cand_lines)
        + "\n\n"
        "Reply ONLY with compact JSON:\n"
        '{"niche_id": <int>, "subniche_id": <int|null>, "reason": "<short>"}\n'
    )

    try:
        llm = get_llm_service(db)
        result = llm.generate_content(
            user_id=str(user_id),
            prompt=prompt,
            request_type="niche_match_from_signals",
            max_tokens=220,
            temperature=0.15,
        )
        content = (result or {}).get("content") or ""
        m = re.search(r"\{[\s\S]*\}", content)
        if not m:
            return out, False
        data = json.loads(m.group(0))
        chosen_nid = int(data.get("niche_id"))
        chosen_sid = data.get("subniche_id", None)
        if chosen_sid is not None:
            try:
                chosen_sid = int(chosen_sid)
            except Exception:
                chosen_sid = None

        allowed = {
            (int(c["niche_id"]), (int(c["subniche_id"]) if c.get("subniche_id") else None))
            for c in candidates
        }
        if (chosen_nid, chosen_sid) not in allowed and (chosen_nid, None) not in {(a, None) for a, _ in allowed}:
            return out, False

        chosen = next(
            (
                c
                for c in candidates
                if int(c["niche_id"]) == chosen_nid
                and (int(c["subniche_id"]) if c.get("subniche_id") else None) == chosen_sid
            ),
            None,
        )
        if not chosen:
            chosen = next(
                (c for c in candidates if int(c["niche_id"]) == chosen_nid and not c.get("subniche_id")),
                None,
            )
            chosen_sid = None
        if not chosen:
            return out, False

        out["niche_id"] = int(chosen["niche_id"])
        out["niche_name"] = chosen["niche_name"]
        out["subniche_id"] = chosen_sid
        out["subniche_name"] = chosen.get("subniche_name") if chosen_sid else None
        out["matched_by"] = "subniche" if chosen_sid else "niche"
        out["confidence"] = max(conf, 0.82)
        return out, True
    except Exception:
        return out, False
