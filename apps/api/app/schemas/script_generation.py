"""Contratos OpenAPI para POST /api/llm/generate-script e metadata do pipeline Expert."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RetentionValidationSegmentItem(BaseModel):
    """Um beat do roteiro após parse dos marcadores inline `m:ss-mm:ss`."""

    model_config = ConfigDict(extra="allow")

    beat_index: int = Field(..., description="Índice 0-based alinhado aos beats PicoClaw")
    timestamp: Optional[str] = Field(None, description='Label como "0:00-0:09"')
    text: str = Field("", description="Texto da narração desse beat")
    target_duration_sec: Optional[float] = Field(
        None,
        description="Duração do beat no vídeo de referência (segundos)",
    )
    target_words: Optional[int] = Field(
        None,
        description="Alvo determinístico: max(4, round(duração × WPS))",
    )
    actual_words: int = Field(0, description="Contagem de palavras no corpo do segmento")
    delta_ratio: Optional[float] = Field(
        None,
        description="(actual_words − target) / target quando target > 0",
    )
    estimated_speech_sec: Optional[float] = Field(
        None,
        description="Estimativa de tempo de fala (actual_words / WPS)",
    )
    status: str = Field(
        ...,
        description="PASS | FAIL | WARNING",
    )
    code: Optional[str] = Field(
        None,
        description="ERR_OVERFLOW_BEAT, WARN_UNDERFLOW_BEAT, ERR_EXTRA_SEGMENT, etc.",
    )


class RetentionValidationResult(BaseModel):
    """
    Resultado da validação pós-LLM (`validate_script_retention`).
    Presente em `metadata.retention_validation` quando há beats de retenção PicoClaw.
    """

    model_config = ConfigDict(extra="allow")

    is_valid: bool = Field(
        ...,
        description="False se overflow por beat, mismatch de contagens ou timestamps inválidos no payload",
    )
    skipped: bool = Field(False, description="True quando não havia beats para validar")
    reason: Optional[str] = Field(None, description="Motivo quando skipped ou falha interna")
    error_codes: list[str] = Field(
        default_factory=list,
        description="ERR_OVERFLOW_BEAT, ERR_BEAT_COUNT_MISMATCH, ERR_PARSE_TIMESTAMP, ERR_ORPHAN_TEXT, …",
    )
    failed_beat_indices: list[int] = Field(
        default_factory=list,
        description="Beats com FAIL de overflow (índices 0-based)",
    )
    segments: list[RetentionValidationSegmentItem] = Field(default_factory=list)
    error_report: str = Field("", description="Dicas curtas para correção")
    language: Optional[str] = None
    wps_used: Optional[float] = Field(None, description="Palavras por segundo usadas no alvo")
    overflow_tolerance: Optional[float] = None
    underflow_warning_ratio: Optional[float] = None
    parsed_segment_count: Optional[int] = None
    beat_count: Optional[int] = None
    detail: Optional[str] = Field(None, description="Trecho de erro quando o validador falhou internamente")


class ScriptGenerationMetadata(BaseModel):
    """
    Metadata da geração (campos variam: endpoint direto vs `generate_script_impl` / Meu Lançamento).
    `extra=allow` preserva chaves futuras sem quebrar validação.
    """

    model_config = ConfigDict(extra="allow")

    retention_validation: Optional[RetentionValidationResult] = Field(
        None,
        description=(
            "Validação determinística roteiro × beats PicoClaw (só quando há reference_retention_beats "
            "no pipeline Expert / Meu Lançamento)"
        ),
    )


class ScriptGenerationResponse(BaseModel):
    """Resposta canónica de POST /api/llm/generate-script."""

    model_config = ConfigDict(extra="forbid")

    script: str = Field(..., description="Roteiro bruto devolvido pelo LLM")
    formatted_script: str = Field(
        default="",
        description="Igual a script na pipeline single_call (marcadores [GANCHO] etc.)",
    )
    narration_ready_text: str = Field(
        default="",
        description="Texto limpo para TTS (etiquetas removidas)",
    )
    metadata: ScriptGenerationMetadata = Field(
        ...,
        description="Custos, modelo, limites e opcionalmente retention_validation",
    )
