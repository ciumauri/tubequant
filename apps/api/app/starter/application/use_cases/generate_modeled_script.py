"""Use case: gera roteiro modelado a partir de um vídeo Outlier de referência."""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session


class GenerateModeledScriptUseCase:
    """
    Gera roteiro estruturado em 4 blocos usando um vídeo Outlier como molde.

    Quando reference_video_title é fornecido, a IA é instruída a copiar a
    espinha dorsal do vídeo de sucesso e aplicar o estilo de gancho escolhido.
    O script retornado contém os marcadores:
        [GANCHO] [DESENVOLVIMENTO] [CONTEÚDO PRINCIPAL] [FECHAMENTO]

    Quando não há referência, delega para generate_script_impl com o formato
    clássico HOOK: ... ROTEIRO: ...
    """

    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        user_id: str,
        niche: str,
        subniche: str,
        topic: str,
        reference_video_title: Optional[str] = None,
        hook_style: Optional[str] = None,
        idea_description: Optional[str] = None,
        duration_minutes: int = 8,
        language: str = "pt-br",
        provider: Optional[str] = None,
        model: Optional[str] = None,
        max_words: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Gera e retorna o roteiro.

        Returns:
            dict com as chaves:
                - script: str  (texto completo, com marcadores de bloco se modelado)
                - hook: str    (gancho extraído, para uso direto)
                - modeled: bool
                - reference_video_title: str | None
                - hook_style: str | None
                - metadata: dict
        """
        from app.api.llm import generate_script_impl, _parse_hook_and_script

        result = generate_script_impl(
            db=self._db,
            user_id=user_id,
            niche=niche,
            subniche=subniche,
            topic=topic,
            idea_description=idea_description,
            duration_minutes=duration_minutes,
            style="educational",
            language=language,
            provider=provider,
            model=model,
            reference_video_title=reference_video_title,
            hook_style=hook_style,
            max_words=max_words,
        )

        raw_script = result.get("script") or ""
        modeled = bool(reference_video_title)

        if modeled:
            hook = self._extract_gancho_block(raw_script)
        else:
            hook, _ = _parse_hook_and_script(raw_script)

        return {
            "script": raw_script,
            "hook": hook,
            "modeled": modeled,
            "reference_video_title": reference_video_title,
            "hook_style": hook_style,
            "metadata": result.get("metadata", {}),
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _extract_gancho_block(self, script: str) -> str:
        """Extrai o conteúdo do bloco [GANCHO] do roteiro modelado."""
        import re
        match = re.search(
            r"\[GANCHO\]\s*(.*?)(?=\[DESENVOLVIMENTO\]|\[CONTEÚDO PRINCIPAL\]|\[FECHAMENTO\]|$)",
            script,
            re.S | re.I,
        )
        if match:
            return match.group(1).strip()[:400]
        # fallback: primeiro parágrafo
        first = script.split("\n\n")[0] if "\n\n" in script else script.split("\n")[0]
        return first[:300].strip()
