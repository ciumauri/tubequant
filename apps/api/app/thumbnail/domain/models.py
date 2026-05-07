"""Modelos de entrada/saída do Thumbnail Prompt Engine."""

from pydantic import BaseModel, Field


class ThumbnailRequest(BaseModel):
    """Request para geração de variações de prompts de thumbnail."""

    video_title: str = Field(..., min_length=1, description="Título do vídeo")
    niche: str | None = Field(None, description="Nicho do canal (opcional)")
    variations: int = Field(5, ge=1, le=20, description="Número de variações (1–20)")
    language: str | None = Field(
        None,
        description="Idioma do canal (ex.: pt-BR, es, en, hi-IN, ur-PK, ja, zh-CN, ko). Se omitido, deduz-se pelo roteiro/título.",
    )
    script_sample: str | None = Field(
        None,
        description="Roteiro (texto completo recomendado) — base obrigatória para a LLM gerar ideias no contexto do vídeo.",
    )


class ThumbnailPrompt(BaseModel):
    """Uma variação de prompt de thumbnail (visual hook + prompt + overlay + emotion + CTR)."""

    video_title: str = Field(..., description="Título do vídeo")
    visual_hook: str = Field(..., description="Conceito visual central (hook)")
    image_prompt: str = Field(..., description="Prompt para geração de imagem (sem texto na imagem)")
    text_overlay: str = Field(..., description="Sugestão de texto para overlay na thumbnail")
    thumbnail_type: str | None = Field(None, description="Tipo: shock, curiosity, transformation, discovery")
    emotion: str | None = Field(None, description="Emoção sugerida (ex.: Shock, Curiosity)")
    ctr_score: float | None = Field(None, ge=0, le=10, description="Potencial de CTR heurístico (0–10)")
