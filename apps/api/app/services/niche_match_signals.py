"""
Match de nicho/subnicho a partir de sinais textuais do canal (título, pilares, títulos de vídeos).

Percorre **todo** o catálogo em BD (nichos + subnichos, nomes e descrições) com similaridade
baseada em tokens e trigramas (Unicode), sem listas fixas por domínio ou idioma.

Se não houver sinal textual suficiente ou todas as pontuações forem ~0, usa o nicho com maior
score de oportunidade (último NicheScore) como fallback explícito.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.niche import Niche, Subniche
from app.repositories.niche_repository import NicheScoreRepository

_TOKEN = re.compile(r"[\w]+", re.UNICODE)


def _fold(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _token_set(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(_fold(text)) if len(t) >= 2}


def _trigram_set(text: str, n: int = 3) -> set[str]:
    f = _fold(text)
    if len(f) < n:
        return {f} if len(f) >= 2 else set()
    return {f[i : i + n] for i in range(len(f) - n + 1)}


def _lexical_score(
    corpus_fold: str,
    corpus_tokens: set[str],
    corpus_trigrams: set[str],
    target_text: str,
) -> float:
    """Similaridade 0+ entre corpus e um texto alvo (nome/descrição de nicho ou subnicho)."""
    if not (target_text or "").strip():
        return 0.0
    tf = _token_set(target_text)
    tt = _trigram_set(target_text)
    t_fold = _fold(target_text)
    if not tf and len(t_fold) < 2:
        return 0.0

    uni_t = corpus_tokens | tf
    inter_t = corpus_tokens & tf
    j_t = len(inter_t) / len(uni_t) if uni_t else 0.0

    if tt and corpus_trigrams:
        uni_g = corpus_trigrams | tt
        inter_g = corpus_trigrams & tt
        j_g = len(inter_g) / len(uni_g) if uni_g else 0.0
    else:
        j_g = 0.0

    sub = 0.0
    for tok in corpus_tokens:
        if len(tok) >= 3 and tok in t_fold:
            sub += 0.09
    for tok in tf:
        if len(tok) >= 3 and tok in corpus_fold:
            sub += 0.09
    sub = min(sub, 1.4)
    return 2.8 * j_t + 1.9 * j_g + sub


def _score_niche_row(
    corpus_fold: str,
    corpus_tokens: set[str],
    corpus_trigrams: set[str],
    n: Niche,
) -> float:
    s = _lexical_score(corpus_fold, corpus_tokens, corpus_trigrams, n.name)
    if n.category:
        s += 0.38 * _lexical_score(corpus_fold, corpus_tokens, corpus_trigrams, n.category)
    if n.description:
        s += 0.24 * _lexical_score(corpus_fold, corpus_tokens, corpus_trigrams, n.description[:1200])
    return s


def _score_subniche_row(
    corpus_fold: str,
    corpus_tokens: set[str],
    corpus_trigrams: set[str],
    sn: Subniche,
) -> float:
    s = 1.05 * _lexical_score(corpus_fold, corpus_tokens, corpus_trigrams, sn.name)
    if sn.description:
        s += 0.22 * _lexical_score(corpus_fold, corpus_tokens, corpus_trigrams, sn.description[:1200])
    return s


def _build_corpus_features(
    channel_title: str,
    pillar_labels: Iterable[str],
    sample_titles: Iterable[str],
) -> tuple[str, set[str], set[str]]:
    toks: set[str] = set()
    tris: set[str] = set()
    folded_pieces: list[str] = []
    for raw in [channel_title, *pillar_labels, *sample_titles]:
        raw = (raw or "").strip()
        if not raw:
            continue
        toks |= _token_set(raw)
        tris |= _trigram_set(raw)
        fd = _fold(raw)
        if fd:
            folded_pieces.append(fd)
    corpus_fold = " ".join(folded_pieces)
    return corpus_fold, toks, tris


def match_niche_subniche_from_signals(
    db: Session,
    *,
    channel_title: str,
    pillar_labels: list[str],
    sample_titles: list[str],
) -> Optional[dict[str, Any]]:
    """
    Retorna dict com niche_id, niche_name, subniche_id?, subniche_name?, matched_by,
    lexical_score, confidence (0-1).
    """
    corpus_fold, corpus_tokens, corpus_trigrams = _build_corpus_features(
        channel_title, pillar_labels, sample_titles
    )
    if not corpus_fold and not corpus_tokens:
        return None

    niches = list(db.scalars(select(Niche)).all())
    subniches = list(db.scalars(select(Subniche)).all())
    if not niches:
        return None

    niche_by_id = {n.id: n for n in niches}
    score_repo = NicheScoreRepository(db)
    latest = score_repo.get_all_latest()
    opportunity: dict[int, float] = {int(s.niche_id): float(s.score) for s in latest}

    candidates: list[tuple[float, str, int, Optional[int], float]] = []
    # (lexical_score, kind, niche_id, subniche_id_or_none, opportunity_tiebreak)

    for n in niches:
        s = _score_niche_row(corpus_fold, corpus_tokens, corpus_trigrams, n)
        candidates.append((s, "niche", int(n.id), None, opportunity.get(int(n.id), 0.0)))

    for sn in subniches:
        nid = int(sn.niche_id)
        if nid not in niche_by_id:
            continue
        s = _score_subniche_row(corpus_fold, corpus_tokens, corpus_trigrams, sn)
        candidates.append((s, "subniche", nid, int(sn.id), opportunity.get(nid, 0.0)))

    candidates.sort(key=lambda x: (x[0], x[4]), reverse=True)
    best_score = candidates[0][0]
    second = candidates[1][0] if len(candidates) > 1 else 0.0

    LEXICAL_FLOOR = 0.035

    if best_score < LEXICAL_FLOOR:
        # Fallback: melhor oportunidade de mercado entre nichos (comportamento genérico)
        best_n = max(niches, key=lambda n: opportunity.get(int(n.id), 0.0))
        conf = 0.15
        return {
            "niche_id": int(best_n.id),
            "niche_name": best_n.name,
            "subniche_id": None,
            "subniche_name": None,
            "matched_by": "opportunity_fallback",
            "lexical_score": round(float(best_score), 4),
            "confidence": conf,
        }

    _, kind, niche_id, sub_id, _ = candidates[0]
    confidence = min(1.0, float(best_score) / (float(second) + 0.08))

    niche = niche_by_id[niche_id]
    sub_name: Optional[str] = None
    if kind == "subniche" and sub_id is not None:
        sn = next((s for s in subniches if int(s.id) == sub_id), None)
        sub_name = sn.name if sn else None
        matched_by = "subniche"
    else:
        sub_id = None
        matched_by = "niche"

    return {
        "niche_id": niche_id,
        "niche_name": niche.name,
        "subniche_id": sub_id,
        "subniche_name": sub_name,
        "matched_by": matched_by,
        "lexical_score": round(float(best_score), 4),
        "confidence": round(float(confidence), 4),
    }
