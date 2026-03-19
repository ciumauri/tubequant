"""
Serviço unificado de legendas que escolhe entre Whisper e heurística.
Prioriza Whisper quando disponível, fallback para heurística.
"""
from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any

from .whisper_subtitle_service import (
    WhisperConfig,
    get_whisper_info,
    preload_whisper_model,
)
from .subtitle_timing import (
    build_subtitle_segments_from_paragraphs,
    build_word_segments_from_subtitle_segments,
    write_ass_word_highlight,
    split_paragraphs_into_cues
)

logger = logging.getLogger(__name__)


class SubtitleMethod:
    """Métodos disponíveis para geração de legendas."""
    WHISPER = "whisper"
    HEURISTIC = "heuristics"


class UnifiedSubtitleService:
    """
    Serviço unificado que gerencia geração de legendas.
    Usa Whisper quando possível, fallback para heurística.
    """
    
    def __init__(
        self,
        prefer_whisper: bool = True,
        whisper_config: Optional[WhisperConfig] = None,
        fallback_to_heuristics: bool = True
    ):
        """
        Inicializa o serviço de legendas.
        
        Args:
            prefer_whisper: Se deve tentar usar Whisper primeiro
            whisper_config: Configuração do modelo Whisper
            fallback_to_heuristics: Se deve usar heurística como fallback
        """
        self.prefer_whisper = prefer_whisper
        self.fallback_to_heuristics = fallback_to_heuristics
        self.whisper_config = whisper_config or WhisperConfig(
            model_size="tiny",
            device="cpu",
            language="auto"  # Detecção automática por padrão
        )
        self.whisper_available = self._check_whisper_availability()
        
        # Pré-carrega modelo se disponível
        if self.whisper_available and self.prefer_whisper:
            try:
                from .whisper_subtitle_service import preload_whisper_model
                preload_whisper_model(self.whisper_config)
                logger.info("Modelo Whisper pré-carregado com sucesso")
            except Exception as e:
                logger.warning(f"Falha ao pré-carregar Whisper: {e}")
                self.whisper_available = False
    
    def _check_whisper_availability(self) -> bool:
        """
        Verifica se Whisper está disponível no ambiente.
        """
        try:
            import whisper
            return True
        except ImportError:
            logger.warning("whisper não disponível, usando apenas heurística")
            return False
        except Exception as e:
            logger.error(f"Erro ao verificar disponibilidade do Whisper: {e}")
            return False
    
    def generate_subtitles(
        self,
        audio_path: Optional[str | Path] = None,
        paragraphs: Optional[List[str]] = None,
        output_path: str | Path = "subtitles.ass",
        total_duration: Optional[float] = None,
        method: Optional[str] = None,
        max_chars: int = 40,
        max_words: int = 8,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Gera legendas usando o método apropriado.
        
        Args:
            audio_path: Caminho para o áudio (requerido para Whisper)
            paragraphs: Lista de parágrafos (requerido para heurística)
            output_path: Caminho de saída para o arquivo .srt
            total_duration: Duração total (requerido para heurística)
            method: Método forçado ("whisper" ou "heuristics")
            max_chars: Máximo de caracteres por legenda
            max_words: Máximo de palavras por legenda
            **kwargs: Parâmetros adicionais
            
        Returns:
            Dicionário com informações sobre a geração
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Decide qual método usar
        selected_method = self._select_method(method, audio_path, paragraphs, total_duration)
        logger.info(f"Método selecionado: {selected_method}")
        logger.info(f"Áudio disponível: {audio_path is not None}")
        logger.info(f"Parágrafos disponíveis: {paragraphs is not None}")
        
        try:
            if selected_method == SubtitleMethod.WHISPER:
                return self._generate_with_whisper(
                    audio_path=audio_path,
                    paragraphs=paragraphs,
                    output_path=output_path,
                    max_chars=max_chars,
                    max_words=max_words,
                    **kwargs
                )
            else:
                return self._generate_with_heuristics(
                    paragraphs=paragraphs,
                    total_duration=total_duration,
                    output_path=output_path,
                    max_chars=max_chars,
                    max_words=max_words,
                    **kwargs
                )
        
        except Exception as e:
            logger.error(f"Erro ao gerar legendas com método {selected_method}: {e}")
            
            # Tenta fallback se disponível
            if (selected_method == SubtitleMethod.WHISPER and 
                self.fallback_to_heuristics and 
                paragraphs and total_duration):
                
                logger.info("Tentando fallback para heurística...")
                return self._generate_with_heuristics(
                    paragraphs=paragraphs,
                    total_duration=total_duration,
                    output_path=output_path,
                    max_chars=max_chars,
                    max_words=max_words,
                    **kwargs
                )
            
            raise
    
    def _select_method(
        self,
        method: Optional[str],
        audio_path: Optional[str | Path],
        paragraphs: Optional[List[str]],
        total_duration: Optional[float]
    ) -> str:
        """
        Seleciona o método apropriado baseado nos parâmetros e disponibilidade.
        """
        # Método explícito
        if method:
            if method == SubtitleMethod.WHISPER:
                if not self.whisper_available:
                    raise ValueError("Whisper solicitado mas não está disponível")
                if not audio_path:
                    raise ValueError("Whisper requer caminho do áudio")
                return SubtitleMethod.WHISPER
            elif method == SubtitleMethod.HEURISTIC:
                if not paragraphs or total_duration is None:
                    raise ValueError("Heurística requer parágrafos e duração total")
                return SubtitleMethod.HEURISTIC
            else:
                raise ValueError(f"Método desconhecido: {method}")
        
        # Seleção automática
        if self.prefer_whisper and self.whisper_available and audio_path:
            return SubtitleMethod.WHISPER
        
        if paragraphs and total_duration is not None:
            return SubtitleMethod.HEURISTIC
        
        raise ValueError(
            "Parâmetros insuficientes. Para Whisper: audio_path. "
            "Para heurística: paragraphs e total_duration"
        )
    
    def _generate_with_whisper(
        self,
        audio_path: str | Path,
        paragraphs: Optional[List[str]] = None,
        output_path: str | Path = "subtitles.ass",
        max_chars: int = 40,
        max_words: int = 8,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Fonte da verdade: arquivo de áudio final (.mp3).
        model.transcribe(audio_path) → segmentos → .srt com segment.text, segment.start, segment.end.
        Roteiro ignorado: legenda = o que a IA ouve, não o que foi escrito.
        """
        logger.info("Legendas: fonte da verdade = áudio (.mp3); transcrevendo com Whisper...")
        logger.info("Áudio: %s", audio_path)

        from app.video.infrastructure.whisper_subtitle_service import generate_ass_word_by_word_from_audio

        window_words = int(max_words or 6)
        ass_path = generate_ass_word_by_word_from_audio(
            audio_path=audio_path,
            output_path=output_path,
            config=self.whisper_config,
            window_words=window_words,
        )

        with open(ass_path, "r", encoding="utf-8") as f:
            content = f.read()
            subtitle_count = content.count("Dialogue:")

        return {
            "method": SubtitleMethod.WHISPER,
            "output_path": str(ass_path),
            "subtitle_count": subtitle_count,
            "whisper_config": {
                "model": self.whisper_config.model_size,
                "device": self.whisper_config.device,
                "language": self.whisper_config.language,
            },
            "max_chars_per_subtitle": max_chars,
            "max_words_per_subtitle": max_words,
        }
    
    def _generate_with_heuristics(
        self,
        paragraphs: List[str],
        total_duration: float,
        output_path: str | Path,
        max_chars: int = 40,
        max_words: int = 8,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Gera legendas usando heurística (método original).
        """
        logger.info(f"Iniciando geração de legendas com heurística...")
        logger.info(f"Parágrafos: {len(paragraphs)}")
        logger.info(f"Duração: {total_duration}s")
        logger.info(f"Limites: max_chars={max_chars}, max_words={max_words}")
        
        # Quebra parágrafos em cues menores
        cues = split_paragraphs_into_cues(
            paragraphs,
            max_chars=max_chars
        )
        
        # Gera segmentos com timing
        segments = build_subtitle_segments_from_paragraphs(
            cues,
            total_duration,
            min_segment_duration=1.0,
            max_segment_duration=7.0
        )

        # Word-by-word highlight em ASS (aproximando timing uniformemente por palavra)
        word_segments = build_word_segments_from_subtitle_segments(segments, min_word_duration=0.04)
        ass_path = write_ass_word_highlight(
            word_segments,
            str(output_path),
            window_words=int(max_words or 6),
        )
        
        return {
            "method": SubtitleMethod.HEURISTIC,
            "output_path": str(ass_path),
            "subtitle_count": len(word_segments),
            "total_paragraphs": len(paragraphs),
            "total_cues": len(cues),
            "max_chars_per_subtitle": max_chars,
            "max_words_per_subtitle": max_words,
            "total_duration": total_duration
        }
    
    def get_service_info(self) -> Dict[str, Any]:
        """
        Retorna informações sobre o serviço de legendas.
        """
        return {
            "whisper_available": self.whisper_available,
            "prefer_whisper": self.prefer_whisper,
            "fallback_to_heuristics": self.fallback_to_heuristics,
            "whisper_info": get_whisper_info() if self.whisper_available else None,
            "whisper_config": {
                "model": self.whisper_config.model_size,
                "device": self.whisper_config.device,
                "language": self.whisper_config.language
            }
        }


# Instância global do serviço (singleton)
_subtitle_service: Optional[UnifiedSubtitleService] = None


def get_subtitle_service(
    prefer_whisper: bool = True,
    whisper_config: Optional[WhisperConfig] = None
) -> UnifiedSubtitleService:
    """
    Retorna instância singleton do serviço de legendas.
    """
    global _subtitle_service
    
    if _subtitle_service is None:
        _subtitle_service = UnifiedSubtitleService(
            prefer_whisper=prefer_whisper,
            whisper_config=whisper_config,
            fallback_to_heuristics=True
        )
    
    return _subtitle_service


def generate_subtitles(
    audio_path: Optional[str | Path] = None,
    paragraphs: Optional[List[str]] = None,
    output_path: str | Path = "subtitles.ass",
    total_duration: Optional[float] = None,
    method: Optional[str] = None,
    max_chars: int = 40,
    max_words: int = 8,
    **kwargs
) -> Dict[str, Any]:
    """
    Função de conveniência para gerar legendas.
    """
    service = get_subtitle_service()
    return service.generate_subtitles(
        audio_path=audio_path,
        paragraphs=paragraphs,
        total_duration=total_duration,
        output_path=output_path,
        method=method,
        max_chars=max_chars,
        max_words=max_words,
        **kwargs
    )

