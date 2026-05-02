"""Testes do match lexical genérico (sem BD)."""
from types import SimpleNamespace

from app.services.niche_match_signals import (
    _build_split_corpus,
    _lexical_score,
    _score_niche_row_split,
    _score_subniche_row_split,
    _topic_alignment_guard,
)
from app.services.channel_model_service import youtube_video_category_primary_hints


def test_lexical_similar_strong_when_shared_tokens():
    primary, full = _build_split_corpus(
        "Investimentos para iniciantes",
        "",
        [],
        ["ações", "dividendos"],
        ["Como montar carteira de FIIs"],
        [],
    )
    cf, toks, tris = full
    s = _lexical_score(cf, toks, tris, "Finanças, investimentos e renda passiva")
    assert s > 0.65


def test_lexical_weak_when_unrelated():
    primary, full = _build_split_corpus("Receitas de bolo vegano", "", [], ["chocolate"], [], [])
    cf, toks, tris = full
    s = _lexical_score(cf, toks, tris, "Astrofísica e cosmologia observacional")
    assert s < 0.35


def test_aviation_pillars_beat_football_despite_noisy_video_title():
    """Título + pilares devem pesar mais que um título de vídeo com ruído (ex.: NFL)."""
    primary, full = _build_split_corpus(
        "Dj's Aviation",
        "",
        [],
        ["News", "Boeing", "Emirates"],
        ["Super Bowl ads 2024 compilation"],
        [],
    )
    n_av = SimpleNamespace(name="Aviação e notícias", category=None, description=None)
    n_fb = SimpleNamespace(name="Futebol Americano NFL", category=None, description=None)
    s_av = _score_niche_row_split(primary, full, n_av)
    s_fb = _score_niche_row_split(primary, full, n_fb)
    assert s_av > s_fb


def test_topic_alignment_guard_reduces_confidence_on_mismatch():
    """
    Se topicCategories indicam claramente outro tema, o guard reduz a confiança
    (não troca o nicho, só força refinamento depois).
    """
    topics = [
        "https://en.wikipedia.org/wiki/Association_football",
        "https://en.wikipedia.org/wiki/Sports",
    ]
    niches = [
        SimpleNamespace(id=1, name="Psychology", category="Health", description=None),
        SimpleNamespace(id=2, name="Sports", category="Sports", description=None),
        SimpleNamespace(id=3, name="Entertainment", category="Entertainment", description=None),
    ]
    subniches = [
        SimpleNamespace(niche_id=1, name="Productivity"),
        SimpleNamespace(niche_id=3, name="Football / Soccer"),
    ]
    winner = niches[0]  # Psychology (errado)
    conf2 = _topic_alignment_guard(
        topic_categories=topics,
        niches=niches,
        subniches=subniches,
        winner_niche=winner,
        best_score=0.18,
        confidence=0.72,
    )
    assert conf2 < 0.55


def test_topic_alignment_guard_noop_when_no_topics():
    niches = [
        SimpleNamespace(id=1, name="Psychology", category="Health", description=None),
        SimpleNamespace(id=2, name="Sports", category="Sports", description=None),
    ]
    conf2 = _topic_alignment_guard(
        topic_categories=[],
        niches=niches,
        subniches=[],
        winner_niche=niches[0],
        best_score=0.18,
        confidence=0.72,
    )
    assert conf2 == 0.72


def test_primary_hints_and_wiki_slugs_favor_football_over_productivity_for_pt_channel():
    """Títulos em PT + catálogo EN: hints (categoria YouTube) e slugs Wikipedia puxam Football / Soccer."""
    primary, full = _build_split_corpus(
        "CazéTV",
        "esportes",
        ["https://en.wikipedia.org/wiki/Association_football"],
        ["Copa", "Gol"],
        ["MELHORES MOMENTOS Flamengo 2 x 0", "NEYMAR highlights copa"],
        [],
        extra_primary_labels=["sports soccer football athletic game highlights competition"],
    )
    sn_foot = SimpleNamespace(name="Football / Soccer", description=None)
    sn_prod = SimpleNamespace(name="Productivity", description=None)
    assert _score_subniche_row_split(primary, full, sn_foot) > _score_subniche_row_split(
        primary, full, sn_prod
    )


def test_youtube_category_hints_majority_sports():
    vids = [{"category_id": "17"} for _ in range(10)] + [{"category_id": "24"} for _ in range(2)]
    hints = youtube_video_category_primary_hints(vids, min_fraction=0.28)
    assert hints
    assert "football" in hints[0].lower()
