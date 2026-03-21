"""
Pipeline de modelagem 1:1 (Map-Reduce): transcrição longa → chunks temporais → LLM por chunk → montagem.

Evita resumo por limite de contexto: cada janela (ex.: 2 min) é modelada com restrição de volume de palavras.
"""

from app.script_modeling.domain.entities import ModelingJobResult, TimeChunk, TranscriptSegment
from app.script_modeling.use_cases.model_video_pipeline import MirrorModelingPipeline

__all__ = [
    "ModelingJobResult",
    "TimeChunk",
    "TranscriptSegment",
    "MirrorModelingPipeline",
]
