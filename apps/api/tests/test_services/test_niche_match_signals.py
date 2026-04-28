"""Testes do match lexical genérico (sem BD)."""
from types import SimpleNamespace

from app.services.niche_match_signals import (
    _build_split_corpus,
    _lexical_score,
    _score_niche_row_split,
)


def test_lexical_similar_strong_when_shared_tokens():
    primary, full = _build_split_corpus(
        "Investimentos para iniciantes",
        ["ações", "dividendos"],
        ["Como montar carteira de FIIs"],
    )
    cf, toks, tris = full
    s = _lexical_score(cf, toks, tris, "Finanças, investimentos e renda passiva")
    assert s > 0.65


def test_lexical_weak_when_unrelated():
    primary, full = _build_split_corpus("Receitas de bolo vegano", ["chocolate"], [])
    cf, toks, tris = full
    s = _lexical_score(cf, toks, tris, "Astrofísica e cosmologia observacional")
    assert s < 0.35


def test_aviation_pillars_beat_football_despite_noisy_video_title():
    """Título + pilares devem pesar mais que um título de vídeo com ruído (ex.: NFL)."""
    primary, full = _build_split_corpus(
        "Dj's Aviation",
        ["News", "Boeing", "Emirates"],
        ["Super Bowl ads 2024 compilation"],
    )
    n_av = SimpleNamespace(name="Aviação e notícias", category=None, description=None)
    n_fb = SimpleNamespace(name="Futebol Americano NFL", category=None, description=None)
    s_av = _score_niche_row_split(primary, full, n_av)
    s_fb = _score_niche_row_split(primary, full, n_fb)
    assert s_av > s_fb
