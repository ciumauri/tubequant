"""Adaptador no-op: usado quando a feature está desligada ou ainda não implementada."""

from __future__ import annotations

from app.integrations.meta_ai_playwright.types import ResultadoMetaAi


class NullMetaAiAdapter:
    """Não abre Playwright; todas as chamadas devolvem falha controlada."""

    __slots__ = ("_erro_codigo",)

    def __init__(self, *, erro_codigo: str = "meta_ai_disabled") -> None:
        self._erro_codigo = erro_codigo

    def disponivel(self) -> bool:
        return False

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
        return ResultadoMetaAi(
            ok=False,
            erro_codigo=self._erro_codigo,
            metadados={"prompt_len": len(prompt or "")},
        )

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
        return ResultadoMetaAi(
            ok=False,
            erro_codigo=self._erro_codigo,
            metadados={"prompt_len": len(prompt or "")},
        )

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
        return ResultadoMetaAi(
            ok=False,
            erro_codigo=self._erro_codigo,
            metadados={"prompt_len": len(prompt_imagem or "")},
        )
