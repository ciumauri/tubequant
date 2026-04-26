"""Contratos e tipos do refinamento RunPod (domínio)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


class RunPodRefineryError(RuntimeError):
    """Falha na geração ou sanitização via RunPod Serverless."""


@dataclass
class NicheDNA:
    """DNA de blindagem por nicho (lista de exclusão + voz) — carregado de niche_dna_shield.json."""

    key: str
    name: str
    style: str
    allowed_terms: List[str] = field(default_factory=list)
    forbidden: List[str] = field(default_factory=list)

    def forbidden_csv(self) -> str:
        return ", ".join(self.forbidden) if self.forbidden else "(none)"
