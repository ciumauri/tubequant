"""
Serviço de legendas usando openai-whisper para sincronia precisa.
Implementação otimizada para CPU usando modelo tiny.
"""
from __future__ import annotations

import re
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

import whisper

from .subtitle_timing import (
    SubtitleSegment,
    write_srt_file_from_segments,
    write_ass_simple_segments,
    split_paragraphs_into_cues,
)
from .subtitle_timing import (
    WordSegment,
    build_word_segments_from_subtitle_segments,
    write_ass_word_highlight,
)

logger = logging.getLogger(__name__)

# 3 linhas no máximo (visual limpo); mais chars por linha para não cortar
_MAX_LINE_CHARS = 40
_MAX_LINES = 3


def _subtitle_text_max_lines(text: str, max_lines: int = _MAX_LINES) -> str:
    """Até max_lines linhas; se sobrar texto, vai na última linha (nunca corta)."""
    if not text or max_lines < 1:
        return ""
    t = " ".join(text.split())
    if len(t) <= _MAX_LINE_CHARS:
        return t
    lines: List[str] = []
    rest = t
    while rest:
        if len(lines) >= max_lines:
            lines[-1] = lines[-1] + " " + rest
            break
        if len(rest) <= _MAX_LINE_CHARS:
            lines.append(rest)
            break
        pos = rest.rfind(" ", 0, _MAX_LINE_CHARS + 1)
        if pos <= 0:
            pos = rest.find(" ", _MAX_LINE_CHARS)
        if pos <= 0:
            pos = _MAX_LINE_CHARS
        lines.append(rest[:pos].strip())
        rest = rest[pos:].strip()
    return "\n".join(lines)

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


def _normalize_for_match(text: str) -> str:
    """Remove pontuação e normaliza para comparação suave com transcrição."""
    if not text:
        return ""
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.lower().split())


def _refine_alignment_by_text(
    script_paragraphs: List[str],
    whisper_segments: List[Dict[str, Any]],
    aligned_segments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Ajusta start de cada parágrafo para o segmento Whisper que melhor casa com o início do texto,
    mantendo ordem e sem sobreposição, para melhorar sincronia legenda/fala.
    """
    if not whisper_segments or not aligned_segments or len(script_paragraphs) != len(aligned_segments):
        return aligned_segments

    refined = []
    for i, (para_text, block) in enumerate(zip(script_paragraphs, aligned_segments)):
        start_time = block["start"]
        end_time = block["end"]
        text_norm = _normalize_for_match(para_text.strip())[:80]
        first_words = " ".join(text_norm.split()[:4])  # primeiras ~4 palavras

        if not first_words:
            refined.append(block)
            continue

        # Encontrar segmento cujo texto contenha o início do parágrafo, dentro da janela [start_time, end_time]
        best_start = start_time
        for ws in whisper_segments:
            s, e = ws["start"], ws["end"]
            if s >= end_time:
                break
            if e <= start_time:
                continue
            seg_text = _normalize_for_match(ws.get("text") or "")
            if first_words in seg_text or seg_text.startswith(first_words[:20]):
                best_start = s
                break
            # Overlap parcial: se as primeiras palavras do parágrafo aparecem neste segmento
            if any(w in seg_text for w in first_words.split()[:2] if len(w) > 2):
                best_start = s
                break

        # Não permitir que start ultrapasse o anterior end (evitar sobreposição)
        if refined and best_start < refined[-1]["end"]:
            best_start = refined[-1]["end"]
        if best_start >= end_time:
            best_start = start_time

        refined.append({
            "start": round(best_start, 2),
            "end": round(end_time, 2),
            "text": block["text"],
        })

    return refined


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

        result = model.transcribe(
            str(audio_path),
            language=detected_language,
            word_timestamps=True,
            verbose=False,
        )

        # Preferir segmentos de frase (start/end por frase) para sync melhor que por palavra
        whisper_segments = []
        for seg in result.get("segments") or []:
            start = seg.get("start")
            end = seg.get("end")
            if start is not None and end is not None:
                whisper_segments.append({
                    "start": float(start),
                    "end": float(end),
                    "text": (seg.get("text") or "").strip(),
                })

        num_paragraphs = len(script_paragraphs)
        if not whisper_segments or num_paragraphs == 0:
            logger.warning("Sem segmentos Whisper ou parágrafos para alinhar")
            return []

        total_duration = whisper_segments[-1]["end"] - whisper_segments[0]["start"]
        aligned_segments = []

        # Distribuir segmentos de frase entre parágrafos (cada parágrafo = bloco de frases)
        if len(whisper_segments) >= num_paragraphs:
            segs_per_para = len(whisper_segments) // num_paragraphs
            for para_index, paragraph in enumerate(script_paragraphs):
                i0 = para_index * segs_per_para
                if para_index == num_paragraphs - 1:
                    i1 = len(whisper_segments) - 1
                else:
                    i1 = min(i0 + segs_per_para - 1, len(whisper_segments) - 1)
                start_time = whisper_segments[i0]["start"]
                end_time = whisper_segments[i1]["end"]
                if end_time - start_time < 0.5:
                    end_time = start_time + 0.5
                aligned_segments.append({
                    "start": round(start_time, 2),
                    "end": round(end_time, 2),
                    "text": paragraph.strip(),
                })
        else:
            # Poucos segmentos: distribuir tempo uniforme
            seg_duration = total_duration / num_paragraphs if num_paragraphs else 1.0
            t0 = whisper_segments[0]["start"]
            for para_index, paragraph in enumerate(script_paragraphs):
                start_time = t0 + para_index * seg_duration
                end_time = start_time + max(0.5, seg_duration)
                if end_time > whisper_segments[-1]["end"]:
                    end_time = whisper_segments[-1]["end"]
                aligned_segments.append({
                    "start": round(start_time, 2),
                    "end": round(end_time, 2),
                    "text": paragraph.strip(),
                })

        # Refino por texto desativado: tendia a adiantar a legenda (start cedo demais)
        # aligned_segments = _refine_alignment_by_text(...)

        logger.info(
            f"Roteiro alinhado: {len(aligned_segments)} segmentos, "
            f"{len(whisper_segments)} frases Whisper (idioma: {detected_language})"
        )
        return aligned_segments
        
    except Exception as e:
        logger.error(f"Erro ao alinhar roteiro com áudio: {e}")
        raise


def build_subtitle_segments_from_whisper(
    aligned_segments: List[Dict[str, Any]],
    max_chars_per_segment: int = 32,
    max_words_per_segment: int = 8,
    min_segment_duration: float = 3.0,
    max_segment_duration: float = 8.0
) -> List[SubtitleSegment]:
    """
    Converte segmentos alinhados do roteiro para SubtitleSegment com quebra inteligente.
    
    Args:
        aligned_segments: Segmentos alinhados do roteiro original
        max_chars_per_segment: Máximo de caracteres por legenda
        max_words_per_segment: Máximo de palavras por legenda
        min_segment_duration: Duração mínima em segundos
        max_segment_duration: Duração máxima em segundos
        
    Returns:
        Lista de SubtitleSegment formatados
    """
    if not aligned_segments:
        return []
    
    segments = []
    index = 1
    
    # Processa cada parágrafo alinhado
    for segment in aligned_segments:
        text = segment["text"]
        start_time = segment["start"]
        end_time = segment["end"]
        
        # Quebra o parágrafo em legendas menores respeitando os limites
        subtitle_cues = split_paragraphs_into_cues(
            [text],
            max_chars=max_chars_per_segment
        )
        if not subtitle_cues:
            continue

        # Duração mínima por legenda para dar tempo de leitura (evitar “some rápido demais”)
        total_duration = max(0.1, end_time - start_time)
        num_cues = len(subtitle_cues)
        min_dur = max(3.0, min_segment_duration)  # pelo menos 3s por cue
        ideal_cue_duration = total_duration / num_cues
        cue_duration = max(min_dur, min(ideal_cue_duration, max_segment_duration))
        if start_time + num_cues * cue_duration > end_time:
            cue_duration = max(min_dur, (end_time - start_time) / num_cues)

        for i, cue_text in enumerate(subtitle_cues):
            cue_start = start_time + (i * cue_duration)
            if cue_start >= end_time:
                break
            cue_end = min(cue_start + cue_duration, end_time)
            if cue_end <= cue_start:
                cue_end = cue_start + min_dur
            cue_end = min(cue_end, end_time)
            # Garantir texto em no máximo 2 linhas (evitar 3+ linhas na tela)
            text_clean = _subtitle_text_max_lines(cue_text.strip())

            segments.append(SubtitleSegment(
                index=index,
                start=round(cue_start, 2),
                end=round(cue_end, 2),
                text=text_clean
            ))
            index += 1
    
    logger.info(f"Gerados {len(segments)} segmentos de legenda a partir de {len(aligned_segments)} parágrafos")
    return segments


def generate_srt_from_audio(
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
) -> str:
    """
    Fonte da verdade das legendas: o áudio final (.mp3).

    - Recebe o arquivo de áudio final (narration.mp3).
    - Usa model.transcribe(audio_path) para obter os segmentos.
    - Cria o .srt usando segment.text, segment.start e segment.end retornados pelo Whisper.
    - Ignora o roteiro original para timing e conteúdo. A legenda é o que a IA ouve, não o que foi escrito.
    """
    config = config or WhisperConfig()
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    model = get_whisper_model(config)

    # model.transcribe(audio_path) → segmentos com .start, .end, .text (nada de roteiro)
    lang = None if config.language == "auto" else config.language
    result = model.transcribe(
        str(audio_path),
        language=lang,
        word_timestamps=False,
        verbose=False,
    )
    raw_segments = result.get("segments") or []
    if not raw_segments:
        logger.warning("Whisper não retornou segmentos para %s", audio_path)
        write_srt_file_from_segments([], str(output_path))
        return str(output_path)

    # .srt só com segment.text, segment.start, segment.end (retorno do Whisper)
    segments: List[SubtitleSegment] = []
    for seg in raw_segments:
        start = seg.get("start")
        end = seg.get("end")
        text = (seg.get("text") or "").strip()
        if start is None or end is None or not text:
            continue
        start_f = float(start)
        end_f = float(end)
        if end_f <= start_f:
            continue
        text_clean = _subtitle_text_max_lines(text)
        segments.append(
            SubtitleSegment(
                index=len(segments) + 1,
                start=round(start_f, 2),
                end=round(end_f, 2),
                text=text_clean,
            )
        )

    write_srt_file_from_segments(segments, str(output_path))
    logger.info(
        "SRT gerado a partir do áudio (Whisper): %s segmentos, arquivo %s",
        len(segments),
        output_path,
    )
    return str(output_path)


def generate_ass_from_audio(
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
) -> str:
    """
    ASS legível: um bloco por segmento do Whisper (sem karaoke palavra-a-palavra).
    Usa word_timestamps=False — mais rápido e estável que highlight por palavra.
    """
    config = config or WhisperConfig()
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    model = get_whisper_model(config)

    lang = None if config.language == "auto" else config.language
    result = model.transcribe(
        str(audio_path),
        language=lang,
        word_timestamps=False,
        verbose=False,
    )
    raw_segments = result.get("segments") or []
    segments: List[SubtitleSegment] = []
    for seg in raw_segments:
        start = seg.get("start")
        end = seg.get("end")
        text = (seg.get("text") or "").strip()
        if start is None or end is None or not text:
            continue
        start_f = float(start)
        end_f = float(end)
        if end_f <= start_f:
            continue
        text_clean = _subtitle_text_max_lines(text)
        segments.append(
            SubtitleSegment(
                index=len(segments) + 1,
                start=round(start_f, 2),
                end=round(end_f, 2),
                text=text_clean,
            )
        )

    write_ass_simple_segments(segments, str(output_path))
    logger.info(
        "ASS simples a partir do áudio (Whisper): %s segmentos, arquivo %s",
        len(segments),
        output_path,
    )
    return str(output_path)


def generate_ass_word_by_word_from_audio(
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
    *,
    window_words: int = 6,
    min_word_duration: float = 0.04,
) -> str:
    """
    Gera arquivo .ass com highlight palavra-a-palavra.
    - Palavra atual (última palavra da janela) em amarelo (#FFFF00) e com pop-up.
    - As anteriores ficam brancas.
    """
    config = config or WhisperConfig()
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {audio_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    model = get_whisper_model(config)

    lang = None if config.language == "auto" else config.language
    result = model.transcribe(
        str(audio_path),
        language=lang,
        word_timestamps=True,
        verbose=False,
    )

    raw_segments = result.get("segments") or []
    if not raw_segments:
        logger.warning("Whisper não retornou segmentos (word_timestamps=True) para %s", audio_path)
        # Gera ASS vazio valido
        write_ass_word_highlight([], str(output_path), window_words=window_words)
        return str(output_path)

    word_segments: List[WordSegment] = []
    idx = 1
    last_end = 0.0
    for seg in raw_segments:
        seg_words = seg.get("words") or []
        if not seg_words:
            continue
        for w in seg_words:
            w_start = w.get("start")
            w_end = w.get("end")
            w_text = (w.get("word") or w.get("text") or "").strip()
            if w_start is None or w_end is None or not w_text:
                continue
            start_f = float(w_start)
            end_f = float(w_end)
            if end_f <= start_f:
                end_f = start_f + min_word_duration
            # evita sobreposicao/retrocesso por arredondamento
            start_f = max(start_f, last_end)
            if end_f <= start_f:
                end_f = start_f + min_word_duration
            word_segments.append(
                WordSegment(index=idx, start=round(start_f, 3), end=round(end_f, 3), word=w_text)
            )
            idx += 1
            last_end = end_f

    # Fallback: se por algum motivo não houver word-level, cai para divisao do texto por segmento.
    if not word_segments:
        subtitle_segments: List[SubtitleSegment] = []
        for seg in raw_segments:
            start = seg.get("start")
            end = seg.get("end")
            text = (seg.get("text") or "").strip()
            if start is None or end is None or not text:
                continue
            end_f = float(end)
            start_f = float(start)
            if end_f <= start_f:
                continue
            subtitle_segments.append(SubtitleSegment(index=0, start=start_f, end=end_f, text=text))

        ws = build_word_segments_from_subtitle_segments(subtitle_segments, min_word_duration=min_word_duration)
        return write_ass_word_highlight(ws, str(output_path), window_words=window_words)

    return write_ass_word_highlight(word_segments, str(output_path), window_words=window_words)


def generate_srt_with_script_alignment(
    script_paragraphs: List[str],
    audio_path: str | Path,
    output_path: str | Path,
    config: Optional[WhisperConfig] = None,
    max_chars: int = 32,
    max_words: int = 8
) -> str:
    """
    [Legado] Gera SRT alinhando roteiro com áudio. Prefira generate_srt_from_audio quando possível.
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
