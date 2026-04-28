"""
Match de nicho/subnicho a partir de sinais textuais do canal (título, pilares, títulos de vídeos).

Percorre **todo** o catálogo em BD (nichos + subnichos, nomes e descrições) com similaridade
baseada em tokens e trigramas (Unicode).

- **Título + pilares** pesam muito mais que títulos de vídeos (menos ruído de palavras genéricas).
- **Descrições** têm peso baixo (são longas e cruzam com muitos canais).
- **Stopwords** comuns reduzem coincidências espúrias.
- **Fallback por score de oportunidade** só quando o sinal textual é claramente fraco (sem pilares
  e poucas palavras no título / amostra); nunca substitui um canal com pilares claros.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable, Optional
from urllib.parse import unquote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.niche import Niche, Subniche
from app.repositories.niche_repository import NicheScoreRepository

_TOKEN = re.compile(r"[\w]+", re.UNICODE)
_WIKI_SLUG = re.compile(r"wikipedia\.org/wiki/([^?#]+)", re.IGNORECASE)


def _wikipedia_topic_slugs(topic_categories: Iterable[str]) -> list[str]:
    """Extrai slugs legíveis de URLs topicCategories (ex.: Association football)."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in topic_categories:
        if not raw or not isinstance(raw, str):
            continue
        m = _WIKI_SLUG.search(raw)
        if not m:
            continue
        slug = unquote(m.group(1)).replace("_", " ").strip()
        if len(slug) < 2:
            continue
        key = slug.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(slug)
    return out

# Palavras muito frequentes em títulos/descrições que não discriminam nicho
_STOPWORDS = frozenset(
    """
    the a an and or for to of in on at by from with without vs vs.
    com sem por para que o os as um uma de da do das dos em no na nos nas
    e ou se ja já ne não mais menos muito pouco todo todos todas
    new novo nova novos novas best top how como quando onde why what who
    video vídeo videos canal channel youtube official live full episode part
    trailer review update news breaking world first last day week year
    seu sua seus suas meu minha this that these those one two get got make
    http https www wikipedia org wiki en pt br com
    """.split()
)


def _topic_alignment_guard(
    *,
    topic_categories: list[str],
    niches: list[Niche],
    subniches: list[Subniche],
    winner_niche: Niche,
    best_score: float,
    confidence: float,
) -> float:
    """
    Se o YouTube devolver topicCategories, usa-as como sinal estrutural para evitar
    confiança alta em match lexical errado.

    Não escolhe nicho "na marra" — apenas reduz confiança para forçar refinamento por LLM.
    """
    topics = [t for t in (topic_categories or []) if (t or "").strip()]
    if not topics:
        return confidence
    # Corpus só de topics (URLs/strings), sem pilares/títulos — é um "check" externo.
    tfold = " ".join(_fold(t) for t in topics if _fold(t))
    if not tfold.strip():
        return confidence
    ttoks: set[str] = set()
    ttris: set[str] = set()
    for t in topics:
        ttoks |= _token_set_filtered(t)
        ttris |= _trigram_set(t)
    if not ttoks and not ttris:
        return confidence

    def _topic_score_for_niche_cluster(n: Niche) -> float:
        base = _lexical_score(tfold, ttoks, ttris, n.name)
        if n.category:
            base += 0.25 * _lexical_score(tfold, ttoks, ttris, n.category)
        max_sn = 0.0
        for sn in subniches:
            if int(sn.niche_id) != int(n.id):
                continue
            max_sn = max(max_sn, _lexical_score(tfold, ttoks, ttris, sn.name))
        return base + 0.9 * max_sn

    best = max((_topic_score_for_niche_cluster(n) for n in niches), default=0.0)
    win = _topic_score_for_niche_cluster(winner_niche)

    # Se topics apontam claramente para outro nicho, não confia num match lexical "alto" sozinho.
    if best >= 0.28 and win <= best - 0.12 and best_score >= 0.12 and confidence >= 0.55:
        return min(confidence, 0.49)
    return confidence


def _fold(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _token_set_raw(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(_fold(text)) if len(t) >= 2}


def _token_set_filtered(text: str) -> set[str]:
    return {t for t in _token_set_raw(text) if t not in _STOPWORDS}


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
    tf = _token_set_filtered(target_text)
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


def _build_split_corpus(
    channel_title: str,
    channel_description: str,
    topic_categories: Iterable[str],
    pillar_labels: Iterable[str],
    sample_titles: Iterable[str],
    sample_descriptions: Iterable[str],
    extra_primary_labels: Optional[Iterable[str]] = None,
) -> tuple[tuple[str, set[str], set[str]], tuple[str, set[str], set[str]]]:
    """
    (primary) = título + pilares — sinal forte.
    (full) = primary + títulos de vídeos — contexto extra com peso menor no score.
    """
    topic_slugs = _wikipedia_topic_slugs(topic_categories)
    extras = [(x or "").strip() for x in (extra_primary_labels or []) if (x or "").strip()]
    # primary = título + pilares + slugs Wikipedia (sinal forte) + hints (ex.: categoria YouTube)
    primary_raw: list[str] = [channel_title, *pillar_labels, *topic_slugs, *extras]
    # full = primary + contexto adicional (descrição, topics e descrições dos vídeos)
    full_raw: list[str] = [
        *primary_raw,
        channel_description,
        *topic_categories,
        *sample_titles,
        *sample_descriptions,
    ]

    def _aggregate(parts: list[str]) -> tuple[str, set[str], set[str]]:
        toks: set[str] = set()
        tris: set[str] = set()
        folded_pieces: list[str] = []
        for raw in parts:
            raw = (raw or "").strip()
            if not raw:
                continue
            toks |= _token_set_filtered(raw)
            tris |= _trigram_set(raw)
            fd = _fold(raw)
            if fd:
                folded_pieces.append(fd)
        return " ".join(folded_pieces), toks, tris

    return _aggregate([p for p in primary_raw]), _aggregate([p for p in full_raw])


def _weak_text_signal(
    channel_title: str,
    pillar_labels: list[str],
    sample_titles: list[str],
) -> bool:
    """True apenas quando quase não há texto para discriminar nicho (aí sim faz sentido fallback por mercado)."""
    if any((p or "").strip() for p in pillar_labels):
        return False
    if len(_token_set_filtered(channel_title)) >= 2:
        return False
    joined = " ".join((t or "").strip() for t in sample_titles[:8])
    if len(_token_set_filtered(joined)) >= 5:
        return False
    return True


def _score_niche_row_split(
    primary: tuple[str, set[str], set[str]],
    full: tuple[str, set[str], set[str]],
    n: Niche,
) -> float:
    pf, pt, pg = primary
    ff, ft, fg = full
    # Nome: muito mais peso no sinal primário (título + pilares)
    s = 3.4 * _lexical_score(pf, pt, pg, n.name) + 1.0 * _lexical_score(ff, ft, fg, n.name)
    if n.category:
        s += 0.32 * _lexical_score(pf, pt, pg, n.category) + 0.1 * _lexical_score(ff, ft, fg, n.category)
    if n.description:
        d = n.description[:900]
        s += 0.06 * _lexical_score(pf, pt, pg, d) + 0.02 * _lexical_score(ff, ft, fg, d)
    return s


def _score_subniche_row_split(
    primary: tuple[str, set[str], set[str]],
    full: tuple[str, set[str], set[str]],
    sn: Subniche,
) -> float:
    pf, pt, pg = primary
    ff, ft, fg = full
    s = 1.08 * (3.4 * _lexical_score(pf, pt, pg, sn.name) + 1.0 * _lexical_score(ff, ft, fg, sn.name))
    if sn.description:
        d = sn.description[:900]
        s += 0.05 * _lexical_score(pf, pt, pg, d) + 0.018 * _lexical_score(ff, ft, fg, d)
    return s


def _name_only_primary(primary: tuple[str, set[str], set[str]], name: str) -> float:
    pf, pt, pg = primary
    return _lexical_score(pf, pt, pg, name)


def match_niche_subniche_from_signals(
    db: Session,
    *,
    channel_title: str,
    channel_description: str = "",
    topic_categories: list[str] | None = None,
    pillar_labels: list[str],
    sample_titles: list[str],
    sample_descriptions: list[str] | None = None,
    extra_primary_labels: list[str] | None = None,
) -> Optional[dict[str, Any]]:
    """
    Retorna dict com niche_id, niche_name, subniche_id?, subniche_name?, matched_by,
    lexical_score, confidence (0-1).
    """
    primary, full = _build_split_corpus(
        channel_title,
        channel_description or "",
        topic_categories or [],
        pillar_labels,
        sample_titles,
        sample_descriptions or [],
        extra_primary_labels=extra_primary_labels,
    )
    corpus_fold, corpus_tokens, _ = full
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
    for n in niches:
        s = _score_niche_row_split(primary, full, n)
        candidates.append((s, "niche", int(n.id), None, opportunity.get(int(n.id), 0.0)))

    for sn in subniches:
        nid = int(sn.niche_id)
        if nid not in niche_by_id:
            continue
        s = _score_subniche_row_split(primary, full, sn)
        candidates.append((s, "subniche", nid, int(sn.id), opportunity.get(nid, 0.0)))

    candidates.sort(key=lambda x: (x[0], x[4]), reverse=True)
    top_combined = candidates[0][0]
    unique_scores = sorted({round(c[0], 6) for c in candidates}, reverse=True)
    second_best = unique_scores[1] if len(unique_scores) > 1 else 0.0

    # Desempate entre candidatos com score próximo do melhor: prioriza acerto no nome só com primary
    RERANK_DELTA = 0.07
    top_band = [c for c in candidates if c[0] >= top_combined - RERANK_DELTA][:30]

    def _rerank_key(c: tuple[float, str, int, Optional[int], float]) -> tuple[float, float]:
        sc, kind, nid, sid, opp = c
        if kind == "subniche" and sid is not None:
            sn = next((s for s in subniches if int(s.id) == sid), None)
            name = sn.name if sn else ""
        else:
            name = niche_by_id[nid].name if nid in niche_by_id else ""
        primary_only = _name_only_primary(primary, name)
        return (primary_only, sc)

    top_band.sort(key=_rerank_key, reverse=True)
    winner = top_band[0]
    best_score = winner[0]

    LEXICAL_FLOOR = 0.028
    weak = _weak_text_signal(channel_title, pillar_labels, sample_titles)

    if best_score < LEXICAL_FLOOR and weak:
        best_n = max(niches, key=lambda n: opportunity.get(int(n.id), 0.0))
        return {
            "niche_id": int(best_n.id),
            "niche_name": best_n.name,
            "subniche_id": None,
            "subniche_name": None,
            "matched_by": "opportunity_fallback",
            "lexical_score": round(float(best_score), 4),
            "confidence": 0.15,
        }

    _, kind, niche_id, sub_id, _ = winner
    confidence = min(1.0, float(best_score) / (float(second_best) + 0.08))
    if best_score < LEXICAL_FLOOR:
        confidence = min(confidence, 0.35)

    niche = niche_by_id[niche_id]
    sub_name: Optional[str] = None
    if kind == "subniche" and sub_id is not None:
        sn = next((s for s in subniches if int(s.id) == sub_id), None)
        sub_name = sn.name if sn else None
        matched_by = "subniche"
    else:
        sub_id = None
        matched_by = "niche"

    confidence = _topic_alignment_guard(
        topic_categories=(topic_categories or []),
        niches=niches,
        subniches=subniches,
        winner_niche=niche,
        best_score=float(best_score),
        confidence=float(confidence),
    )

    return {
        "niche_id": niche_id,
        "niche_name": niche.name,
        "subniche_id": sub_id,
        "subniche_name": sub_name,
        "matched_by": matched_by,
        "lexical_score": round(float(best_score), 4),
        "confidence": round(float(confidence), 4),
    }


def rank_niche_candidates_from_signals(
    db: Session,
    *,
    channel_title: str,
    channel_description: str = "",
    topic_categories: list[str] | None = None,
    pillar_labels: list[str],
    sample_titles: list[str],
    sample_descriptions: list[str] | None = None,
    limit: int = 15,
    extra_primary_labels: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Retorna os top candidatos (nicho/subnicho) com score lexical combinado.
    Útil para refinamento por LLM (escolher entre candidatos plausíveis).
    """
    primary, full = _build_split_corpus(
        channel_title,
        channel_description or "",
        topic_categories or [],
        pillar_labels,
        sample_titles,
        sample_descriptions or [],
        extra_primary_labels=extra_primary_labels,
    )
    corpus_fold, corpus_tokens, _ = full
    if not corpus_fold and not corpus_tokens:
        return []

    niches = list(db.scalars(select(Niche)).all())
    subniches = list(db.scalars(select(Subniche)).all())
    if not niches:
        return []
    niche_by_id = {int(n.id): n for n in niches}

    score_repo = NicheScoreRepository(db)
    latest = score_repo.get_all_latest()
    opportunity: dict[int, float] = {int(s.niche_id): float(s.score) for s in latest}

    candidates: list[tuple[float, str, int, Optional[int], float]] = []
    for n in niches:
        nid = int(n.id)
        s = _score_niche_row_split(primary, full, n)
        candidates.append((s, "niche", nid, None, opportunity.get(nid, 0.0)))
    for sn in subniches:
        nid = int(sn.niche_id)
        if nid not in niche_by_id:
            continue
        s = _score_subniche_row_split(primary, full, sn)
        candidates.append((s, "subniche", nid, int(sn.id), opportunity.get(nid, 0.0)))

    candidates.sort(key=lambda x: (x[0], x[4]), reverse=True)

    out: list[dict[str, Any]] = []
    seen: set[tuple[int, Optional[int]]] = set()
    for sc, kind, nid, sid, opp in candidates:
        key = (nid, sid)
        if key in seen:
            continue
        seen.add(key)
        niche = niche_by_id.get(nid)
        if not niche:
            continue
        sub_name: Optional[str] = None
        if kind == "subniche" and sid is not None:
            sn = next((s for s in subniches if int(s.id) == sid), None)
            sub_name = sn.name if sn else None
        out.append(
            {
                "niche_id": nid,
                "niche_name": niche.name,
                "subniche_id": sid,
                "subniche_name": sub_name,
                "kind": kind,
                "score": round(float(sc), 4),
                "opportunity_score": round(float(opp or 0.0), 4),
            }
        )
        if len(out) >= max(1, int(limit)):
            break
    return out
