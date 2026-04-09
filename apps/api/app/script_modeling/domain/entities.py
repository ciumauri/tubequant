"""Entidades do pipeline de modelagem espelhada (1:1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TranscriptSegment:
    """Um trecho de transcrição com timestamps (Whisper / JSON / SRT parseado)."""

    start: float
    end: float
    text: str


@dataclass
class TimeChunk:
    """Bloco temporal do outlier (janela fixa em segundos)."""

    sequence_index: int
    start_sec: float
    end_sec: float
    original_text: str
    word_count_orig: int = 0
    modeled_text: Optional[str] = None
    word_count_gen: Optional[int] = None
    attempts: int = 0
    is_validated: bool = False


@dataclass
class ModelingJobResult:
    """Resultado final do pipeline + metadados para auditoria."""

    final_script: str
    total_duration_sec: float
    original_wpm: float
    target_word_count: int
    final_word_count: int
    chunks: List[TimeChunk] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    status: str = "SUCCESS"  # SUCCESS | WARNING | FAILED
