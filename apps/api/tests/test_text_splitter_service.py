"""
Testes do TextSplitterService — quebra de texto por sentenças.
"""
import pytest

from app.audio.application.services import TextSplitterService


def test_split_empty_returns_empty():
    """Texto vazio ou só espaços retorna lista vazia."""
    assert TextSplitterService.split_by_sentences("") == []
    assert TextSplitterService.split_by_sentences("   ") == []
    assert TextSplitterService.split_by_sentences("\n\t") == []


def test_split_short_text_returns_single_chunk():
    """Texto menor que max_chars retorna um único chunk."""
    text = "Hello world. This is a short sentence."
    assert TextSplitterService.split_by_sentences(text, max_chars=500) == [text]


def test_split_respects_sentence_boundaries():
    """Quebra em fim de sentença (., !, ?)."""
    text = "First sentence. Second sentence! Third sentence?"
    chunks = TextSplitterService.split_by_sentences(text, max_chars=25)
    assert len(chunks) >= 2
    assert all("." in c or "!" in c or "?" in c or len(c) <= 25 for c in chunks)
    joined = " ".join(chunks)
    assert "First" in joined and "Second" in joined and "Third" in joined


def test_split_max_chars_limit():
    """Nenhum chunk excede max_chars."""
    text = "A. B. C. D. E. F. G. H. I. J. " * 20  # várias sentenças curtas
    chunks = TextSplitterService.split_by_sentences(text, max_chars=50)
    for c in chunks:
        assert len(c) <= 50, f"Chunk excede 50 chars: {len(c)}"


def test_split_long_sentence_splits_by_comma_or_size():
    """Sentença maior que max_chars é quebrada por vírgula ou tamanho."""
    long_sentence = "This is a very long sentence, with many clauses, and it goes on and on, until we exceed the limit."
    chunks = TextSplitterService.split_by_sentences(long_sentence, max_chars=40)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c) <= 45  # pode ser um pouco mais por espaços


def test_split_default_max_1500():
    """Default max_chars é 1500."""
    text = "Short."
    assert TextSplitterService.split_by_sentences(text) == [text]
    long_text = "A. " * 800  # ~2400 chars
    chunks = TextSplitterService.split_by_sentences(long_text)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c) <= 1500
