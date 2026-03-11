"""
Value objects para configuração de estilo do Suno Master Studio.
Domínio puro: sem I/O, sem dependências de framework.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class StyleConfig:
    """
    Configuração de estilo para geração de prompt técnico Suno v4.
    Usado pelo prompt_builder para injetar camadas de mixagem.
    """
    genre_base: str
    """Gênero principal (ex.: Lofi Hip Hop, Synthwave, Bossa Nova)."""
    energy: int = 50
    """Energia do canal, 0-100. >80 ativa tags de high-energy/club."""
    nostalgia: int = 30
    """Nostalgia / vibe retrô, 0-100. >70 ativa vintage/analog/tape."""
    era: Optional[str] = None
    """Assinatura sonora de época (ex.: 1970s Warm Analog, 1980s Neon Synth, 2026 Modern Crisp)."""
    genre_fusion: Optional[str] = None
    """Segundo gênero para fusão (ex.: Bossa Nova + Trap)."""
    instrumental: bool = True
    """Se True, injeta 'no vocals' e termos para mix instrumental."""
    reference_audio_id: Optional[str] = None
    """Quando presente (upload URL ou ID), geração é cover/remix; prompt foca em textura/instrumentação."""
    remix_preset: Optional[str] = None
    """Preset de transformação (ex.: acoustic_soul, cyberpunk_drift). Força tags do preset no prompt."""

    def __post_init__(self) -> None:
        if not 0 <= self.energy <= 100:
            raise ValueError("energy must be 0-100")
        if not 0 <= self.nostalgia <= 100:
            raise ValueError("nostalgia must be 0-100")
