from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from typing import Optional


FFMPEG_BINARY = shutil.which("ffmpeg") or "ffmpeg"


def apply_subtitles_ffmpeg(
    input_path: str,
    subtitles_path: str,
    output_path: Optional[str] = None,
    *,
    codec: str = "libx264",
    preset: str = "ultrafast",
    threads: str | int = "auto",
    fps: int = 30,
) -> str:
    """
    Aplica legendas usando o filtro `subtitles` do FFmpeg via linha de comando.

    - Usa codec libx264 com preset ultrafast e threads automáticos.
    - Estilo fixo de legenda para evitar processamento gráfico pesado:
      Fonte Arial-Bold, cor amarela, borda preta.
    """
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {input_path}")
    if not os.path.isfile(subtitles_path):
        raise FileNotFoundError(f"Arquivo de legendas não encontrado: {subtitles_path}")

    # threads=0 ativa auto-detecção de núcleos pelo FFmpeg
    threads_value = "0" if str(threads).lower() in {"auto", "0"} else str(threads)

    # Paths com espaços precisam ser escapados na expressão do filtro, não no argv.
    # Usamos escapamento simples de backslashes e dois-pontos.
    subtitles_escaped = subtitles_path.replace("\\", "\\\\").replace(":", "\\:")

    is_ass = subtitles_path.lower().endswith(".ass")

    if is_ass:
        # Para .ass nós controlamos estilo no próprio arquivo (palavra atual em amarelo, etc).
        subtitles_filter = f"subtitles={shlex.quote(subtitles_escaped)}"
    else:
        # Força estilo simples no libass para reduzir custo gráfico.
        # PrimaryColour amarelo (&H00BBGGRR) → &H0000FFFF (amarelo), OutlineColour preto.
        force_style = (
            "FontName=Montserrat ExtraBold,"
            "FontSize=24,"
            "PrimaryColour=&H0000FFFF,"
            "OutlineColour=&H00000000,"
            "BorderStyle=1,"
            "Outline=3,"
            "Shadow=0,"
            "Alignment=2,"
            "MarginV=30"
        )
        subtitles_filter = f"subtitles={shlex.quote(subtitles_escaped)}:force_style={shlex.quote(force_style)}"

    # Movimento temporal leve no passo FFmpeg (barato em CPU comparado ao overlay MoviePy):
    # noise com flag temporal ("t") gera pequenas variações entre frames, evitando aparência de slideshow estático.
    # Pode ser desligado via env VIDEO_ENABLE_FFMPEG_MOTION_OVERLAY=0.
    motion_overlay_enabled = (os.getenv("VIDEO_ENABLE_FFMPEG_MOTION_OVERLAY", "1").strip().lower() in {"1", "true", "yes"})
    if motion_overlay_enabled:
        # Ruído temporal muito leve (evita “chuva de pixels” e transição estranha).
        # alls=1 costuma ser imperceptível ao olho mas muda pixels frame a frame.
        # Ajuste: VIDEO_FFMPEG_MOTION_NOISE=2 para mais força; 0 desliga só o noise (mantém só legendas).
        try:
            noise_level = int(os.getenv("VIDEO_FFMPEG_MOTION_NOISE", "1").strip() or "1")
        except ValueError:
            noise_level = 1
        if noise_level <= 0:
            vf_filter = subtitles_filter
        else:
            noise_level = max(1, min(noise_level, 4))
            motion_filter = f"noise=alls={noise_level}:allf=t"
            vf_filter = f"{subtitles_filter},{motion_filter}"
    else:
        vf_filter = subtitles_filter

    if output_path is None:
        base, ext = os.path.splitext(input_path)
        output_path = base + "_subtitled" + (ext or ".mp4")

    cmd = [
        FFMPEG_BINARY,
        "-y",
        "-i",
        input_path,
        "-vf",
        vf_filter,
        "-c:v",
        codec,
        "-preset",
        preset,
        "-threads",
        threads_value,
        "-r",
        str(fps),
        "-fps_mode",
        "cfr",
        "-c:a",
        "copy",
        output_path,
    ]

    # Executa o FFmpeg em subprocesso, capturando logs para depuração em caso de erro.
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"FFmpeg falhou ao aplicar legendas (code={proc.returncode}): {proc.stderr[-800:]}"
        )

    return output_path


def safe_cleanup_srt(path: str, *, base_dir: str | None = None) -> None:
    """
    Remove um arquivo temporario de legendas (.srt/.ass), garantindo que esteja dentro de base_dir (quando fornecido).
    Usado após upload do MP4 final para o R2.
    """
    try:
        if not path or not path.lower().endswith(".srt"):
            if not path.lower().endswith(".ass"):
                return
        if base_dir:
            base_dir_abs = os.path.abspath(base_dir)
            path_abs = os.path.abspath(path)
            if not path_abs.startswith(base_dir_abs):
                return
        if os.path.isfile(path):
            os.remove(path)
    except Exception:
        # Best-effort cleanup; não deve quebrar o fluxo principal.
        pass

