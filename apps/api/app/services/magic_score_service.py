"""
Motor de inteligência: Magic Score e identificador de Outliers.
Usado no Explorador de Vídeos para validar viabilidade de keywords/nichos.
"""
import math


def calculate_magic_score(
    view_count: int | None,
    channel_sub_count: int | None,
    has_small_channel_high_vph: bool = False,
) -> int:
    """
    Calcula o Magic Score (0-100) de uma palavra-chave/vídeo.
    - Volume (60%): baseado em view_count (proxy para VPH quando não temos VPH real)
    - Dificuldade (40%): baseado em subscriber_count médio (menos subs = mais fácil)
    - Bónus: se canais pequenos (<50k) têm VPH alto, dificuldade baixa drasticamente.

    Quando channel_sub_count é None, usa apenas volume (0-60) + 20 default para dificuldade.
    """
    volume_score = 0.0
    difficulty_score = 20.0  # default: dificuldade média (20/40)

    if view_count and view_count > 0:
        # Volume: log scale para normalizar (1k=~20, 100k=~40, 1M=~50, 10M=~60)
        log_views = math.log10(max(view_count, 1))
        volume_score = min(60.0, log_views * 10)  # log10(1M)=6 -> 60

    if channel_sub_count is not None and channel_sub_count > 0:
        # Dificuldade: menos subs = mais fácil = maior score
        # 50k subs = médio (20), 500k = difícil (35), 5M = muito difícil (40)
        # <50k com alto volume = bónus (dificuldade baixa)
        if has_small_channel_high_vph or (channel_sub_count < 50_000 and view_count and view_count > 100_000):
            difficulty_score = 40.0  # Oportunidade: canal pequeno pode ganhar views
        else:
            log_subs = math.log10(max(channel_sub_count, 1))
            difficulty_score = max(0.0, 40.0 - log_subs * 8)  # 10k=~35, 100k=~25, 1M=~15

    total = volume_score + difficulty_score
    return max(0, min(100, int(round(total))))


def is_outlier(view_count: int | None, channel_sub_count: int | None) -> bool:
    """
    Vídeo é Outlier quando: Video_Views > (Channel_Subscribers * 6).
    Indica que o conteúdo 'furou a bolha' (ex: 1M views em canal de 161k).
    Multiplicador 6 captura casos onde views >> subs sem ser excessivamente restritivo.
    Retorna False se não tivermos ambos os valores.
    """
    if view_count is None or channel_sub_count is None or channel_sub_count <= 0:
        return False
    return view_count > (channel_sub_count * 6)


# Nichos de baixo CPM / risco de monetização (especificação)
NICHES_TO_AVOID = [
    "Compilações",
    "Kids",
    "Meditação",
    "Motivacional Genérico",
    "Compliation",
    "Kids Content",
    "Meditation",
    "Generic Motivation",
]
