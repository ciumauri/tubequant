"""
Serviço de legendas usando openai-whisper para sincronia precisa.
Implementação otimizada para CPU usando modelo tiny.
"""
from __future__ import annotations

import re
import logging
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

import whisper

from .subtitle_timing import SubtitleSegment, write_srt_file_from_segments

logger = logging.getLogger(__name__)

# Singleton para o modelo Whisper (evita recarregar a cada renderização)
_whisper_model: Optional[whisper.Whisper] = None
_model_name: str = "tiny"


def detect_script_language(paragraphs: List[str]) -> str:
    """
    Detecta idioma principal do roteiro baseado em palavras-chave.
    
    Args:
        paragraphs: Lista de parágrafos do roteiro
        
    Returns:
        Código do idioma: 'en', 'pt', 'es', 'fr', 'de', 'it', etc.
    """
    if not paragraphs:
        return "en"  # Default para inglês
    
    # Junta todo o texto para análise
    full_text = " ".join(paragraphs).lower()
    
    # Palavras-chave por idioma
    language_indicators = {
        'pt': {
            'words': ['que', 'de', 'a', 'o', 'e', 'do', 'da', 'em', 'um', 'uma', 'para', 'com', 'não', 'se', 'por', 'mais', 'mas', 'como', 'os', 'das', 'dos', 'ao'],
            'common_chars': 'ãõáéíóúâêîôûç',
            'threshold': 0.15
        },
        'es': {
            'words': ['que', 'de', 'la', 'el', 'en', 'un', 'una', 'con', 'por', 'para', 'como', 'los', 'las', 'del', 'más', 'muy', 'sin', 'pero'],
            'common_chars': 'ñáéíóúü',
            'threshold': 0.15
        },
        'fr': {
            'words': ['que', 'de', 'le', 'la', 'et', 'les', 'des', 'pour', 'avec', 'dans', 'une', 'un', 'il', 'elle', 'nous', 'vous', 'ils', 'elles'],
            'common_chars': 'àâäæçéèêëïîôùûüÿœ',
            'threshold': 0.12
        },
        'de': {
            'words': ['der', 'die', 'das', 'und', 'in', 'den', 'von', 'zu', 'mit', 'auf', 'für', 'ist', 'sind', 'war', 'haben', 'werden'],
            'common_chars': 'äöüß',
            'threshold': 0.12
        },
        'it': {
            'words': ['il', 'la', 'lo', 'le', 'di', 'del', 'della', 'un', 'una', 'con', 'per', 'in', 'che', 'non', 'ma', 'se', 'da'],
            'common_chars': 'àèéìíîòóù',
            'threshold': 0.12
        }
    }
    
    # Conta palavras por idioma
    language_scores = {}
    total_words = len(full_text.split())
    
    for lang, indicators in language_indicators.items():
        score = 0
        
        # Conta palavras-chave
        for word in indicators['words']:
            word_count = full_text.count(f' {word} ')
            score += word_count
        
        # Verifica caracteres especiais
        char_count = sum(1 for char in full_text if char in indicators['common_chars'])
        score += char_count * 2  # Peso maior para caracteres especiais
        
        # Normaliza pelo total de palavras
        if total_words > 0:
            normalized_score = score / total_words
            language_scores[lang] = normalized_score
    
    # Encontra o idioma com maior score
    if language_scores:
        best_lang = max(language_scores, key=language_scores.get)
        if language_scores[best_lang] >= language_indicators[best_lang]['threshold']:
            logger.info(f"Idioma detectado: {best_lang} (score: {language_scores[best_lang]:.3f})")
            return best_lang
    
    # Default para inglês se não detectar nada
    logger.info("Idioma não detectado, usando inglês como default")
    return "en"


@dataclass
class WhisperConfig:
    """Configuração do modelo Whisper."""
    model_size: str = "tiny"  # tiny, base, small, medium, large
    device: str = "cpu"      # cpu ou cuda
    language: str = "auto"   # auto para detectar, ou 'en', 'pt', 'es', etc.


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


def align_script_with_audio(
    script_paragraphs: List[str],
    audio_path: str | Path,
    config: Optional[WhisperConfig] = None
) -> List[Dict[str, Any]]:
    """
    Usa Whisper para obter timestamps precisos e alinha com o roteiro existente.
    Detecta idioma automaticamente.
    
    Args:
        script_paragraphs: Parágrafos do roteiro original (qualquer idioma)
        audio_path: Caminho para o áudio narrado
        config: Configuração do Whisper
        
    Returns:
        Lista de segmentos com start, end e text do roteiro
    """
    config = config or WhisperConfig()
    audio_path = Path(audio_path)
    
    if not audio_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")
    
    logger.info(f"Alinhando roteiro com áudio: {audio_path}")
    logger.info(f"Parágrafos do roteiro: {len(script_paragraphs)}")
    
    # Detecta idioma do roteiro
    if config.language == "auto":
        detected_language = detect_script_language(script_paragraphs)
        config.language = detected_language
    else:
        detected_language = config.language
    
    logger.info(f"Idioma configurado para Whisper: {detected_language}")
    
    try:
        model = get_whisper_model(config)
        
        # Transcreve áudio para obter timestamps (não usamos o texto)
        result = model.transcribe(
            str(audio_path),
            language=detected_language,
            word_timestamps=True,
            verbose=False
        )
        
        # Pega os timestamps da transcrição
        audio_timestamps = []
        for segment in result["segments"]:
            if "words" in segment and segment["words"]:
                for word_info in segment["words"]:
                    audio_timestamps.append({
                        "start": word_info["start"],
                        "end": word_info["end"],
                        "text": word_info["word"]
                    })
        
        # Alinha o roteiro original com os timestamps
        aligned_segments = []
        para_index = 0
        
        for paragraph in script_paragraphs:
            # Se temos timestamps suficientes, usa o primeiro disponível
            if para_index < len(audio_timestamps):
                timestamp = audio_timestamps[para_index]
                aligned_segments.append({
                    "start": round(timestamp["start"], 2),
                    "end": round(timestamp["end"], 2),
                    "text": paragraph.strip()  # Usa o roteiro original!
                })
            else:
                # Fallback: distribui tempo uniformemente
                start_time = para_index * 2.0  # 2s por parágrafo
                end_time = start_time + 2.0
                aligned_segments.append({
                    "start": start_time,
                    "end": end_time,
                    "text": paragraph.strip()
                })
            
            para_index += 1
        
        logger.info(f"Roteiro alinhado: {len(aligned_segments)} segmentos (idioma: {detected_language})")
        return aligned_segments
        
    except Exception as e:
        logger.error(f"Erro ao alinhar roteiro com áudio: {e}")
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


def generate_srt_with_script_alignment(
    script_paragraphs: List[str],
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
    max_chars: int = 40,
    max_words: int = 8
) -> str:
    """
    Gera arquivo SRT alinhando o roteiro original com timestamps do áudio.
    
    Args:
        script_paragraphs: Parágrafos do roteiro original (em inglês)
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
        # 1. Alinha roteiro com áudio usando Whisper para timestamps
        aligned_segments = align_script_with_audio(script_paragraphs, audio_path, config)
        
        # 2. Converte para SubtitleSegment com quebra inteligente
        subtitle_segments = build_subtitle_segments_from_whisper(
            aligned_segments,
            max_chars_per_segment=max_chars,
            max_words_per_segment=max_words
        )
        
        # 3. Escreve arquivo SRT
        result_path = write_srt_file_from_segments(subtitle_segments, str(output_path))
        
        logger.info(f"SRT alinhado gerado com sucesso: {result_path}")
        logger.info(f"Total de legendas: {len(subtitle_segments)}")
        logger.info(f"Roteiro original preservado: {len(script_paragraphs)} parágrafos")
        
        return result_path
        
    except Exception as e:
        logger.error(f"Erro ao gerar SRT alinhado: {e}")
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
