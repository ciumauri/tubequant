"""DTOs estáveis para o fornecedor Meta AI (Playwright)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ResultadoMetaAi:
    """Resultado de uma geração imagem/vídeo no Meta.ai."""

    ok: bool
    erro_codigo: str | None = None
    storage_id: str | None = None
    url_publica: str | None = None
    metadados: dict[str, Any] = field(default_factory=dict)
