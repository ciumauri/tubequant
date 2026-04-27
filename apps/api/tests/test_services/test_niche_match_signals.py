"""Testes do match lexical genérico (sem BD)."""
from app.services.niche_match_signals import _build_corpus_features, _lexical_score


def test_lexical_similar_strong_when_shared_tokens():
    cf, toks, tris = _build_corpus_features(
        "Investimentos para iniciantes",
        ["ações", "dividendos"],
        ["Como montar carteira de FIIs"],
    )
    s = _lexical_score(cf, toks, tris, "Finanças, investimentos e renda passiva")
    assert s > 0.65


def test_lexical_weak_when_unrelated():
    cf, toks, tris = _build_corpus_features("Receitas de bolo vegano", ["chocolate"], [])
    s = _lexical_score(cf, toks, tris, "Astrofísica e cosmologia observacional")
    assert s < 0.35
