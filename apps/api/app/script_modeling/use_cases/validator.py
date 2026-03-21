"""Validação de densidade palavra-a-palavra (anti-resumo)."""

from __future__ import annotations

from typing import Tuple

from app.script_modeling.domain.pacing import count_words


def validate_modeling_density(
    original_text: str,
    generated_text: str,
    *,
    tolerance: float = 0.15,
) -> Tuple[bool, str]:
    """
    Garante que a IA não 'economizou' palavras (resumiu).

    tolerance: fração mínima aceitável em relação ao original (ex.: 0.15 => aceita 85%+).
    """
    original_count = count_words(original_text)
    generated_count = count_words(generated_text)
    if original_count <= 0:
        return True, "Sem texto original para comparar."
    min_required = original_count * (1.0 - tolerance)
    if generated_count < min_required:
        return (
            False,
            f"Resumo detectado: {generated_count}/{original_count} palavras "
            f"(mínimo ~{int(min_required)}).",
        )
    return True, "Densidade OK"
