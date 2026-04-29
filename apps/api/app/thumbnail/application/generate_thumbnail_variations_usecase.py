"""Use case: ideias de thumbnail só via LLM (BYOK) a partir do roteiro. Sem heurística."""

from sqlalchemy.orm import Session

from app.thumbnail.domain.thumbnail_i18n import normalize_thumbnail_lang


class GenerateThumbnailVariationsUseCase:
    """
    Gera N ideias lendo o roteiro (e título) com a LLM do utilizador.
    O contexto vem só do material enviado (sem bancos por tópico no backend).
    """

    def execute(
        self,
        db: Session,
        user_id: str,
        video_title: str,
        variations: int = 5,
        niche: str | None = None,
        *,
        language: str | None = None,
        script_sample: str | None = None,
    ) -> list[dict]:
        from app.api.llm import get_llm_service
        from app.services.thumbnail_ideas_llm import generate_thumbnail_ideas_with_llm

        lang = normalize_thumbnail_lang(language, script_sample or video_title)
        llm = get_llm_service(db)
        return generate_thumbnail_ideas_with_llm(
            llm,
            user_id,
            script=script_sample or "",
            video_title=video_title,
            niche=niche,
            lang=lang,
            count=variations,
        )
