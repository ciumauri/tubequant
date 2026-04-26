"""DTOs e validações Pydantic para geração de vídeo a partir de JSON.

Contrato: grupos → cenas → elementos (imagem). Limites alinhados a roteiros dark longos / vídeo longform (GUIA até 260 linhas).
Ref.: docs/VIDEO_GENERATION_JSON.md
"""

MAX_SCENES_PER_GROUP = 260
MAX_TOTAL_VIDEO_SECONDS = 1200

from typing import Annotated, Literal, Union

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic import RootModel


ResolutionKind = Literal["full-hd", "hd", "sd"]

PositionKind = Literal[
    "center-center",
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center-top",
    "center-bottom",
]


class ImageElement(BaseModel):
    """Elemento do tipo imagem em uma cena."""

    model_config = ConfigDict(extra="ignore")

    type: Literal["image"] = "image"
    src: str = Field(..., description="URL da imagem (GET público); em modo stock usada como fallback para termos de busca")
    stock_query: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "stock_query",
            "stockQuery",
            "stock_video_query",
            "stockVideoQuery",
            "video_stock_query",
            "b_roll_prompt",
            "bRollPrompt",
            "prompt_b_roll",
            "promptBRoll",
            "b_roll",
            "visual_prompt",
            "visualPrompt",
            "scene_prompt_en",
            "scene_prompt",
            "what_to_show",
            "whatToShow",
        ),
        description="Termos / prompt B-roll para stock (Pexels/Pixabay) em local_stock.",
    )
    position: PositionKind = Field(..., description="Posição no frame")
    duration: float = Field(
        default=10.0, ge=0.1, le=MAX_TOTAL_VIDEO_SECONDS, description="Segundos por imagem"
    )
    zoom: float = Field(default=2.0, ge=1.0, le=5.0, description="Fator de zoom progressivo")


class VideoElement(BaseModel):
    """Clip de vídeo (ex.: Meta AI guardado em storage) como B-roll da cena."""

    model_config = ConfigDict(extra="ignore")

    type: Literal["video"] = "video"
    src: str = Field(
        ...,
        description="URL ou path API do MP4 (ex. /api/video/generated-video/{id})",
    )
    stock_query: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "stock_query",
            "stockQuery",
            "stock_video_query",
            "stockVideoQuery",
            "video_stock_query",
            "b_roll_prompt",
            "bRollPrompt",
            "prompt_b_roll",
            "promptBRoll",
            "b_roll",
            "visual_prompt",
            "visualPrompt",
            "scene_prompt_en",
            "scene_prompt",
            "what_to_show",
            "whatToShow",
        ),
        description="Termos B-roll para stock (não usado em clipes Meta locais).",
    )
    position: PositionKind = Field(..., description="Posição no frame")
    duration: float = Field(
        default=10.0, ge=0.1, le=MAX_TOTAL_VIDEO_SECONDS, description="Duração alvo no timeline"
    )
    zoom: float = Field(
        default=2.0, ge=1.0, le=5.0, description="Reservado; clipes vídeo usam cover+fit como stock"
    )


SceneElement = Annotated[Union[ImageElement, VideoElement], Field(discriminator="type")]


class Scene(BaseModel):
    """Uma cena: lista de elementos (imagens)."""

    model_config = ConfigDict(extra="ignore")

    b_roll_prompt: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "b_roll_prompt",
            "bRollPrompt",
            "stock_video_query",
            "stockVideoQuery",
            "prompt_b_roll",
            "promptBRoll",
            "what_to_show",
            "whatToShow",
            "visual_prompt",
            "visualPrompt",
            "scene_prompt_en",
            "b_roll",
        ),
        description="Prompt B-roll ao nível da cena: aplicado a elementos sem stock_query.",
    )
    elements: list[SceneElement] = Field(..., min_length=1, description="Elementos da cena")

    @model_validator(mode="after")
    def propagate_scene_b_roll_to_elements(self) -> "Scene":
        scene_q = (self.b_roll_prompt or "").strip()
        if not scene_q:
            return self
        new_els: list[SceneElement] = []
        for el in self.elements:
            if (el.stock_query or "").strip():
                new_els.append(el)
            else:
                new_els.append(el.model_copy(update={"stock_query": scene_q}))
        return self.model_copy(update={"elements": new_els})


class Group(BaseModel):
    """Um grupo: resolução + lista de cenas (máx. 260 cenas por grupo, canal dark longform)."""

    model_config = ConfigDict(extra="ignore")

    resolution: ResolutionKind = Field(..., description="full-hd | hd | sd")
    scenes: list[Scene] = Field(..., min_length=1, description="Cenas do grupo")

    @field_validator("scenes")
    @classmethod
    def max_scenes_per_group(cls, v: list[Scene]) -> list[Scene]:
        if len(v) > MAX_SCENES_PER_GROUP:
            raise ValueError(f"Número máximo de cenas por grupo é {MAX_SCENES_PER_GROUP}")
        return v


class VideoGenerationConfig(RootModel[list[Group]]):
    """Payload completo: lista de grupos. Valida duração total <= MAX_TOTAL_VIDEO_SECONDS."""

    @model_validator(mode="after")
    def validate_total_duration(self) -> "VideoGenerationConfig":
        total = 0.0
        for group in self.root:
            for scene in group.scenes:
                for el in scene.elements:
                    total += el.duration
        if total > MAX_TOTAL_VIDEO_SECONDS:
            raise ValueError(
                f"Duração total dos vídeos ({total:.1f}s) excede o limite permitido de "
                f"{MAX_TOTAL_VIDEO_SECONDS} segundos."
            )
        return self


def parse_video_config(data: list[dict]) -> list[Group]:
    """Valida e parseia o JSON de entrada (lista de grupos). Levanta ValueError se inválido."""
    config = VideoGenerationConfig.model_validate(data)
    return list(config.root)
