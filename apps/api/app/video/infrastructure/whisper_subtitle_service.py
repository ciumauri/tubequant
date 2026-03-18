"""
Serviço de legendas usando openai-whisper para sincronia precisa.
Implementação otimizada para CPU usando modelo tiny.
"""
from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

import whisper

from .subtitle_timing import SubtitleSegment, write_srt_file_from_segments

logger = logging.getLogger(__name__)

# Singleton para o modelo Whisper (evita recarregar a cada renderização)
_whisper_model: Optional[whisper.Whisper] = None
_model_name: str = "tiny"


@dataclass
class WhisperConfig:
    """Configuração do modelo Whisper."""
    model_size: str = "tiny"  # tiny, base, small, medium, large
    device: str = "cpu"      # cpu ou cuda
    language: str = "pt"     # pt para português, en para inglês


def get_whisper_model(config: Optional[WhisperConfig] = None) -> whisper.Whisper:
    """
    Retorna instância singleton do modelo Whisper.
    Carrega apenas uma vez para economizar memória e tempo.
    """
    global _whisper_model, _model_name
    
    config = config or WhisperConfig()
    
    # Se o modelo já foi carregado com a mesma configuração, reutiliza
    if _whisper_model is None or config.model_size != _model_name:
        
        logger.info(f"Carregando modelo Whisper: {config.model_size} ({config.device})")
        
        try:
            _whisper_model = whisper.load_model(
                config.model_size,
                device=config.device
            )
            _model_name = config.model_size
            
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
    Transcreve áudio usando openai-whisper com timestamps precisos.
    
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
        
        # Transcreve com timestamps detalhados
        result = model.transcribe(
            str(audio_path),
            language=config.language,
            word_timestamps=True,  # Importante para precisão
            verbose=False
        )
        
        precise_segments = []
        
        # Processa cada segmento
        for segment in result["segments"]:
            # Quebra segmentos longos em palavras individuais se necessário
            if "words" in segment and segment["words"]:
                for word_info in segment["words"]:
                    precise_segments.append({
                        "start": round(word_info["start"], 2),
                        "end": round(word_info["end"], 2),
                        "text": word_info["word"].strip()
                    })
            else:
                # Fallback se word_timestamps não disponível
                precise_segments.append({
                    "start": round(segment["start"], 2),
                    "end": round(segment["end"], 2),
                    "text": segment["text"].strip()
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
    
    # Agrupa palavras em legendas coesas
    current_words = []
    current_start = None
    
    for word_info in whisper_segments:
        word = word_info["text"]
        start_time = word_info["start"]
        end_time = word_info["end"]
        
        # Inicia novo segmento
        if current_start is None:
            current_start = start_time
        
        current_words.append(word)
        current_text = " ".join(current_words)
        
        # Verifica se deve quebrar aqui
        should_break = (
            len(current_words) >= max_words_per_segment or
            len(current_text) >= max_chars_per_segment or
            word.endswith(('.', '!', '?', ',', ';', ':'))  # Pontuação natural
        )
        
        if should_break and current_words:
            # Calcula duração
            segment_end = max(end_time, current_start + min_segment_duration)
            segment_end = min(segment_end, current_start + max_segment_duration)
            
            segments.append(SubtitleSegment(
                index=index,
                start=current_start,
                end=segment_end,
                text=current_text.strip()
            ))
            
            index += 1
            current_words = []
            current_start = None
    
    # Processa palavras restantes
    if current_words and current_start is not None:
        current_text = " ".join(current_words)
        last_word = whisper_segments[-1]
        segment_end = max(last_word["end"], current_start + min_segment_duration)
        segment_end = min(segment_end, current_start + max_segment_duration)
        
        segments.append(SubtitleSegment(
            index=index,
            start=current_start,
            end=segment_end,
            text=current_text.strip()
        ))
    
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
    global _whisper_model, _model_name
    
    if _whisper_model is None:
        return {
            "loaded": False,
            "model": None,
            "device": None
        }
    
    return {
        "loaded": True,
        "model": _model_name,
        "device": _whisper_model.device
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
