"""
Serviço de legendas usando faster-whisper para sincronia precisa.
Implementação otimizada para CPU com quantização int8.
"""
from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from faster_whisper import WhisperModel

from .subtitle_timing import SubtitleSegment, write_srt_file_from_segments

logger = logging.getLogger(__name__)

# Singleton para o modelo Whisper (evita recarregar a cada renderização)
_whisper_model: Optional[WhisperModel] = None
_model_path: str = "tiny"
_device: str = "cpu"
_compute_type: str = "int8"


@dataclass
class WhisperConfig:
    """Configuração do modelo Whisper."""
    model_size: str = "tiny"  # tiny, base, small, medium, large
    device: str = "cpu"      # cpu ou cuda
    compute_type: str = "int8"  # int8 para CPU (menos memória), float16 para GPU
    language: str = "pt"     # pt para português, en para inglês


def get_whisper_model(config: Optional[WhisperConfig] = None) -> WhisperModel:
    """
    Retorna instância singleton do modelo Whisper.
    Carrega apenas uma vez para economizar memória e tempo.
    """
    global _whisper_model, _model_path, _device, _compute_type
    
    config = config or WhisperConfig()
    
    # Se o modelo já foi carregado com a mesma configuração, reutiliza
    if (_whisper_model is None or 
        config.model_size != _model_path or 
        config.device != _device or 
        config.compute_type != _compute_type):
        
        logger.info(f"Carregando modelo Whisper: {config.model_size} ({config.device}, {config.compute_type})")
        
        try:
            _whisper_model = WhisperModel(
                config.model_size,
                device=config.device,
                compute_type=config.compute_type
            )
            _model_path = config.model_size
            _device = config.device
            _compute_type = config.compute_type
            
            logger.info(f"Modelo Whisper carregado com sucesso")
            
        except Exception as e:
            logger.error(f"Erro ao carregar modelo Whisper: {e}")
            raise
    
    return _whisper_model


def transcribe_audio_with_whisper(
    audio_path: str | Path,
    config: Optional[WhisperConfig] = None
) -> List[Dict[str, Any]]:
    """
    Transcreve áudio usando faster-whisper com timestamps precisos.
    
    Args:
        audio_path: Caminho para o arquivo de áudio (.mp3, .wav, etc)
        config: Configuração do modelo Whisper
        
    Returns:
        Lista de segmentos com start, end e text
    """
    config = config or WhisperConfig()
    audio_path = Path(audio_path)
    
    if not audio_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")
    
    logger.info(f"Transcrevendo áudio: {audio_path}")
    
    try:
        model = get_whisper_model(config)
        
        # Transcreve com beam_size=5 para melhor precisão
        segments, info = model.transcribe(
            str(audio_path),
            beam_size=5,
            language=config.language,
            vad_filter=True  # Remove silêncios
        )
        
        logger.info(f"Detected language '{info.language}' with probability {info.language_probability}")
        
        precise_segments = []
        for segment in segments:
            precise_segments.append({
                "start": round(segment.start, 2),  # 2 casas decimais de precisão
                "end": round(segment.end, 2),
                "text": segment.text.strip()
            })
        
        logger.info(f"Transcrição concluída: {len(precise_segments)} segmentos")
        return precise_segments
        
    except Exception as e:
        logger.error(f"Erro na transcrição Whisper: {e}")
        raise


def build_subtitle_segments_from_whisper(
    whisper_segments: List[Dict[str, Any]],
    max_chars_per_segment: int = 40,
    max_words_per_segment: int = 8,
    min_segment_duration: float = 1.0,
    max_segment_duration: float = 7.0
) -> List[SubtitleSegment]:
    """
    Converte segmentos do Whisper para SubtitleSegment com quebra inteligente.
    
    Args:
        whisper_segments: Segmentos gerados pelo Whisper
        max_chars_per_segment: Máximo de caracteres por legenda
        max_words_per_segment: Máximo de palavras por legenda
        min_segment_duration: Duração mínima em segundos
        max_segment_duration: Duração máxima em segundos
        
    Returns:
        Lista de SubtitleSegment formatados
    """
    if not whisper_segments:
        return []
    
    segments = []
    index = 1
    
    for whisper_seg in whisper_segments:
        text = whisper_seg["text"]
        start_time = whisper_seg["start"]
        end_time = whisper_seg["end"]
        
        # Quebra texto longo em múltiplas legendas
        words = text.split()
        
        if len(words) <= max_words_per_segment and len(text) <= max_chars_per_segment:
            # Texto curto, usa como está
            duration = end_time - start_time
            duration = max(min_segment_duration, min(max_segment_duration, duration))
            
            segments.append(SubtitleSegment(
                index=index,
                start=start_time,
                end=start_time + duration,
                text=text
            ))
            index += 1
        else:
            # Texto longo, quebra em partes
            current_words = []
            current_start = start_time
            total_words = len(words)
            
            for i, word in enumerate(words):
                current_words.append(word)
                
                # Verifica se deve quebrar aqui
                should_break = (
                    len(current_words) >= max_words_per_segment or
                    len(" ".join(current_words)) >= max_chars_per_segment or
                    i == total_words - 1  # Última palavra
                )
                
                if should_break and current_words:
                    segment_text = " ".join(current_words)
                    
                    # Calcula tempo proporcional para este segmento
                    words_ratio = len(current_words) / total_words
                    segment_duration = (end_time - start_time) * words_ratio
                    segment_duration = max(min_segment_duration, min(max_segment_duration, segment_duration))
                    
                    segment_end = current_start + segment_duration
                    
                    segments.append(SubtitleSegment(
                        index=index,
                        start=current_start,
                        end=segment_end,
                        text=segment_text
                    ))
                    
                    index += 1
                    current_start = segment_end
                    current_words = []
    
    return segments


def generate_srt_with_whisper(
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
    max_chars: int = 40,
    max_words: int = 8
) -> str:
    """
    Gera arquivo SRT usando Whisper para timestamps precisos.
    
    Args:
        audio_path: Caminho para o áudio narrado
        output_path: Caminho para salvar o arquivo .srt
        config: Configuração do Whisper
        max_chars: Máximo de caracteres por legenda
        max_words: Máximo de palavras por legenda
        
    Returns:
        Caminho do arquivo SRT gerado
    """
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    
    # Garante que o diretório de saída existe
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # 1. Transcreve áudio com Whisper
        whisper_segments = transcribe_audio_with_whisper(audio_path, config)
        
        # 2. Converte para SubtitleSegment com quebra inteligente
        subtitle_segments = build_subtitle_segments_from_whisper(
            whisper_segments,
            max_chars_per_segment=max_chars,
            max_words_per_segment=max_words
        )
        
        # 3. Escreve arquivo SRT
        result_path = write_srt_file_from_segments(subtitle_segments, str(output_path))
        
        logger.info(f"SRT gerado com sucesso: {result_path}")
        logger.info(f"Total de legendas: {len(subtitle_segments)}")
        
        return result_path
        
    except Exception as e:
        logger.error(f"Erro ao gerar SRT com Whisper: {e}")
        raise


def get_whisper_info() -> Dict[str, Any]:
    """
    Retorna informações sobre o modelo Whisper carregado.
    """
    global _whisper_model, _model_path, _device, _compute_type
    
    if _whisper_model is None:
        return {
            "loaded": False,
            "model": None,
            "device": None,
            "compute_type": None
        }
    
    return {
        "loaded": True,
        "model": _model_path,
        "device": _device,
        "compute_type": _compute_type
    }


def preload_whisper_model(config: Optional[WhisperConfig] = None) -> bool:
    """
    Pré-carrega o modelo Whisper para evitar delay na primeira renderização.
    
    Returns:
        True se carregou com sucesso, False caso contrário
    """
    try:
        get_whisper_model(config)
        return True
    except Exception as e:
        logger.error(f"Erro ao pré-carregar modelo Whisper: {e}")
        return False
