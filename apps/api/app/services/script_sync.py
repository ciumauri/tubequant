"""
Sincronia roteiro ↔ cenas: calcula em qual segundo cada bloco de B-roll deve entrar.
Usado pelo Guia Viral de Produção (tempo ~155 palavras/min).
"""


def calculate_sync_guide(
    clean_script: str,
    visual_prompts: list[str],
    wpm: float = 155.0,
) -> list[dict]:
    """
    Calcula o tempo de entrada de cada cena baseado no texto limpo.
    Média: 155 palavras por minuto (~2.58 palavras por segundo).
    Divide o script em N blocos (N = número de prompts); cada bloco vira uma linha do guia.

    Returns:
        Lista de dicts: timestamp (ex. "00:00 - 00:15"), narration (trecho), prompt, duration_secs.
    """
    if not clean_script or not (clean_script := clean_script.strip()):
        return []
    if not visual_prompts:
        return []

    words = clean_script.split()
    total_words = len(words)
    if total_words == 0:
        return []

    num_scenes = len(visual_prompts)
    words_per_sec = wpm / 60.0
    guide = []
    current_time = 0.0
    word_idx = 0

    for i in range(num_scenes):
        start_idx = word_idx
        is_last = i == num_scenes - 1
        end_idx = total_words if is_last else start_idx + (total_words // num_scenes)
        word_idx = end_idx
        scene_words = words[start_idx:end_idx]
        scene_text = " ".join(scene_words)
        word_count = len(scene_words)
        duration = word_count / words_per_sec
        end_time = current_time + duration

        start_str = f"{int(current_time // 60):02d}:{int(current_time % 60):02d}"
        end_str = f"{int(end_time // 60):02d}:{int(end_time % 60):02d}"

        guide.append({
            "timestamp": f"{start_str} - {end_str}",
            "narration": scene_text,
            "prompt": visual_prompts[i] if i < len(visual_prompts) else "",
            "duration_secs": round(duration, 2),
        })
        current_time = end_time

    return guide
