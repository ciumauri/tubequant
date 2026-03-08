"""
Geração de descrição viral (YOUTUBE_READY.txt) e SEO para kit de canal de música.
Lógica pura: entrada = lista de faixas (título, duração) + metadados do álbum.
"""
from typing import Any


def _format_timestamp(seconds: float) -> str:
    """Converte segundos em M:SS ou H:MM:SS."""
    if seconds is None or seconds < 0:
        return "0:00"
    total = int(round(seconds))
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def generate_viral_description(
    tracks: list[dict[str, Any]],
    *,
    album_title: str = "Mix 2026",
    style_name: str = "Lofi",
    hashtags: str = "#MusicMix #Lofi #SunoAI #StudyBeats",
    retention_hook: str = "O segredo está na faixa 3.",
) -> str:
    """
    Gera o conteúdo de YOUTUBE_READY.txt: título, tracklist com timestamps,
    sobre o álbum, gatilhos de inscrição e retenção, hashtags.
    """
    lines = []
    title_line = f"🚀 {album_title} - {style_name} Mix 2026"
    lines.append(title_line)
    lines.append("")
    lines.append("Submerja nesta experiência sonora exclusiva gerada por IA de alta fidelidade.")
    lines.append("Perfeito para: #Estudar #Trabalhar #Relaxar")
    lines.append("")
    lines.append("---")
    lines.append("🎵 TRACKLIST (Suno v4 Engine):")
    lines.append("")
    current_sec = 0.0
    for i, t in enumerate(tracks):
        ts = _format_timestamp(current_sec)
        title = (t.get("title") or t.get("name") or f"Faixa {i + 1}").strip()
        lines.append(f"{ts} - {title}")
        dur = t.get("duration")
        if dur is not None:
            try:
                current_sec += float(dur)
            except (TypeError, ValueError):
                current_sec += 180.0  # fallback 3 min
        else:
            current_sec += 180.0
    lines.append("")
    lines.append("---")
    if retention_hook:
        lines.append(f"✨ {retention_hook}")
        lines.append("")
    lines.append("✨ SOBRE ESTE ÁLBUM:")
    lines.append(
        "Este projeto foi desenvolvido utilizando engenharia sonora de ponta para garantir "
        "frequências que auxiliam na concentração e relaxamento. Cada faixa foi masterizada "
        "em 44.1kHz para máxima clareza."
    )
    lines.append("")
    lines.append("---")
    lines.append("📌 INSCREVA-SE para mais vibrações diárias.")
    lines.append("Deixe um comentário dizendo qual faixa foi sua favorita!")
    lines.append("")
    lines.append(hashtags)
    return "\n".join(lines)


def generate_seo_txt(
    album_title: str,
    style_name: str,
    *,
    tags: list[str] | None = None,
    description_intro: str = "Mix instrumental para estudar, trabalhar e relaxar.",
) -> str:
    """
    Gera conteúdo de SEO.txt: título sugerido, descrição curta e tags para YouTube.
    """
    title = f"{album_title} - {style_name} Mix 2026"
    default_tags = [
        "music mix",
        "lofi",
        "study music",
        "work music",
        "relax",
        "instrumental",
        "suno",
        "ai music",
        style_name.lower(),
    ]
    tag_list = tags if tags else default_tags
    tag_line = ", ".join(tag_list[:30])  # limite razoável
    lines = [
        "TÍTULO SUGERIDO (YouTube):",
        title,
        "",
        "DESCRIÇÃO CURTA:",
        description_intro,
        "",
        "TAGS (separadas por vírgula):",
        tag_line,
    ]
    return "\n".join(lines)
