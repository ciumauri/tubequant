"""Contratos (Protocol) — o núcleo da app só deve depender disto."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.integrations.meta_ai_playwright.types import ResultadoMetaAi


@runtime_checkable
class MetaAiGenerationPort(Protocol):
    """Geração via Meta.ai UI; implementação concreta = Playwright (fase posterior)."""

    def disponivel(self) -> bool:
        """True se o adaptador real está pronto para chamadas (sessão + deps)."""
        ...

    async def gerar_imagem(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None = None,
        reference_paths: list[str] | None = None,
        timeout_s: float = 480.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        ...

    async def gerar_video(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None = None,
        reference_paths: list[str] | None = None,
        timeout_s: float = 600.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        ...

    async def gerar_cena_imagem_e_video(
        self,
        prompt_imagem: str,
        *,
        prompt_video: str | None = None,
        aspect_ratio: str | None = None,
        timeout_imagem_s: float = 480.0,
        timeout_video_s: float = 600.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        """
        Uma sessão browser: gera imagem, anexa o mesmo frame ao modo vídeo e gera o clip.
        ``storage_id`` no resultado = imagem; vídeo em ``metadados["scene_video_storage_id"]``.
        """
        ...


@runtime_checkable
class MetaStorageSink(Protocol):
    """Persistência após download local; implementação = wrappers R2/filesystem existentes."""

    async def save_image_bytes(
        self,
        data: bytes,
        *,
        user_id: str,
        project_id: str | None,
        content_type: str,
    ) -> str:
        """Devolve identificador usado pelo storage (ex.: id para URL interna)."""
        ...

    async def save_video_path(
        self,
        path: str,
        *,
        user_id: str,
        project_id: str | None,
    ) -> str:
        ...
