"""
Constrói o comando FFmpeg (argv) a partir de RenderRecipe — drift corrigido por duration_sec.

Usa ``filter_complex``: normaliza cada visual (scale/crop/fps), áudio mestre com ``atrim``,
e ``concat`` para juntar segmentos sem concat demuxer (codecs/FPS heterogéneos).
"""

from __future__ import annotations

import logging
import os
import re
import shutil
from typing import List, Optional, Tuple

from app.schemas.render import RenderRecipe, RenderSegment
from app.video.domain.styles import resolve_stitch_subtitle_force_style
from app.video.infrastructure.ffprobe_media import ffprobe_media_duration_sec

logger = logging.getLogger(__name__)

_RESOLUTION_RE = re.compile(r"^\d+x\d+$")

# FPS de trabalho uniforme antes do concat (Shorts/Reels típicos).
_OUTPUT_FPS = 30

# Ducking BGM (sidechaincompress) — padrão “rede social”; futuro: expor via BackgroundMusic.
_DUCK_THRESHOLD = 0.1
_DUCK_RATIO = 20
_DUCK_ATTACK_MS = 20
_DUCK_RELEASE_MS = 200

def _escape_subtitles_filter_path(path: str) -> str:
    """Escapa path para uso em ``subtitles=`` dentro de ``-filter_complex``."""
    p = path.replace("\\", "/")
    return p.replace(":", r"\:").replace("'", r"\'")


def _parse_resolution(resolution: str) -> Tuple[int, int]:
    w, _, h = resolution.strip().lower().partition("x")
    return int(w), int(h)


def _fmt_duration(seconds: float) -> str:
    """Formato compacto aceite pelo FFmpeg em trim/atrim."""
    s = f"{seconds:.6f}".rstrip("0").rstrip(".")
    return s if s else "0"


def freeze_pad_seconds(target_sec: float, visual_duration_sec: Optional[float]) -> float:
    """
    Segundos a acrescentar com ``tpad=stop_mode=clone`` quando o stock é mais curto que o áudio.

    ``visual_duration_sec``: duração do ficheiro visual (ffprobe). Se ``None`` (metadados ilegíveis),
    assume-se duração visual 0 e pad de todo o beat — primeiro frame congelado até ``target_sec``.
    """
    if visual_duration_sec is None:
        return max(0.0, target_sec)
    shown = min(visual_duration_sec, target_sec)
    return max(0.0, target_sec - shown)


class FFmpegRecipeBuilder:
    """Lógica pura: recipe → lista de argumentos para subprocess (ffmpeg)."""

    def validate_recipe(self, recipe: RenderRecipe, segments: List[RenderSegment]) -> None:
        if not segments:
            raise ValueError("Nenhum segmento para stitch.")
        if not _RESOLUTION_RE.match(recipe.resolution or ""):
            raise ValueError(f"resolution inválida (use WxH): {recipe.resolution!r}")
        for s in segments:
            if s.duration_sec <= 0:
                raise ValueError(f"duration_sec deve ser > 0 (index={s.index}).")
            if getattr(s, "audio_start_sec", 0.0) < 0:
                raise ValueError(f"audio_start_sec deve ser >= 0 (index={s.index}).")

    def build_ffmpeg_argv(
        self,
        recipe: RenderRecipe,
        segments: List[RenderSegment],
        output_path: str,
        subtitle_paths: Optional[List[Optional[str]]] = None,
        bgm_path: Optional[str] = None,
    ) -> List[str]:
        """
        Gera argv completo: ``ffmpeg ... -y output_path``.

        Montagem:
            Para cada segmento ``i``: ``-i áudio_i -i visual_i`` → índices ``2*i`` (A) e ``2*i+1`` (V).

        Imagem: ``loop`` infinito no primeiro frame, depois scale/crop/fps/trim.

        Vídeo: scale/crop/fps e ``trim=duration`` ao tempo do áudio (áudio é mestre).

        Áudio: ``atrim`` + ``aformat`` + ``aresample`` para o ``concat`` aceitar todos os beats.

        Stock de vídeo mais curto que ``duration_sec``: após ``trim``, ``tpad=stop_mode=clone``
        estende com o último frame até igualar o áudio (cronômetro acumulado preservado).

        ``subtitle_paths``: paralelo a ``segments`` — path absoluto de .srt por beat ou None.

        ``bgm_path``: ficheiro local da trilha (já staged). Índice do input = ``2 * n`` após
        ``-stream_loop -1`` + ``-i`` (``n`` = número de segmentos).
        """
        self.validate_recipe(recipe, segments)
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
        w, h = _parse_resolution(recipe.resolution)
        fps = _OUTPUT_FPS
        force_style = resolve_stitch_subtitle_force_style(recipe.subtitle_style)
        use_bgm = bool(bgm_path)
        if use_bgm and not os.path.isfile(bgm_path or ""):
            raise ValueError("bgm_path inválido ou ficheiro inexistente.")

        argv_inputs: List[str] = []
        chains: List[str] = []

        for i, seg in enumerate(segments):
            argv_inputs.extend(["-i", seg.audio_path])
            argv_inputs.extend(["-i", seg.visual_path])

            a_idx = 2 * i
            v_idx = 2 * i + 1
            dur = _fmt_duration(seg.duration_sec)

            sub_path: Optional[str] = None
            if subtitle_paths is not None and i < len(subtitle_paths):
                sub_path = subtitle_paths[i]
            has_sub = bool(sub_path)

            if seg.asset_type == "image":
                core = (
                    f"[{v_idx}:v]loop=loop=-1:size=1:start=0,"
                    f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                    f"crop={w}:{h},setsar=1,"
                    f"fps={fps},"
                    f"trim=duration={dur},setpts=PTS-STARTPTS"
                )
            else:
                probed = ffprobe_media_duration_sec(seg.visual_path)
                pad = freeze_pad_seconds(seg.duration_sec, probed)
                if probed is None:
                    logger.warning(
                        "ffprobe sem duração para visual (index=%s); pad total do beat com tpad",
                        seg.index,
                    )
                elif pad > 1e-6:
                    logger.debug(
                        "beat visual freeze pad=%.4fs (probed=%s target=%s index=%s)",
                        pad,
                        probed,
                        seg.duration_sec,
                        seg.index,
                    )
                core = (
                    f"[{v_idx}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                    f"crop={w}:{h},setsar=1,"
                    f"fps={fps},"
                    f"trim=duration={dur},setpts=PTS-STARTPTS"
                )
                if pad > 1e-6:
                    core += f",tpad=stop_mode=clone:stop_duration={_fmt_duration(pad)}"

            if has_sub:
                chains.append(core + f"[prep{i}]")
                esc = _escape_subtitles_filter_path(sub_path or "")
                chains.append(
                    f"[prep{i}]subtitles={esc}:force_style='{force_style}'[v{i}]"
                )
            else:
                chains.append(core + f"[v{i}]")

            a0 = max(0.0, float(getattr(seg, "audio_start_sec", 0.0) or 0.0))
            a1 = a0 + float(seg.duration_sec)
            a_chain = (
                f"[{a_idx}:a]atrim=start={_fmt_duration(a0)}:end={_fmt_duration(a1)},asetpts=PTS-STARTPTS,"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"aresample=48000[a{i}]"
            )
            chains.append(a_chain)

        n = len(segments)
        if use_bgm:
            concat_inputs_v = "".join(f"[v{i}]" for i in range(n))
            chains.append(f"{concat_inputs_v}concat=n={n}:v=1:a=0[v_out]")
            concat_inputs_a = "".join(f"[a{i}]" for i in range(n))
            chains.append(f"{concat_inputs_a}concat=n={n}:v=0:a=1[voice_raw]")
            total_dur = sum(s.duration_sec for s in segments)
            dur_s = _fmt_duration(total_dur)
            bgm_idx = 2 * n
            if recipe.background_music:
                vol_raw = float(recipe.background_music.volume)
                ducking = bool(recipe.background_music.ducking)
            else:
                vol_raw = 0.25
                ducking = True
            vol_s = f"{max(0.0, vol_raw):.6f}".rstrip("0").rstrip(".") or "0"
            chains.append(
                f"[{bgm_idx}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,aresample=48000,"
                f"atrim=duration={dur_s},asetpts=PTS-STARTPTS,volume={vol_s}[bgm_trim]"
            )
            if ducking:
                chains.append(
                    f"[bgm_trim][voice_raw]sidechaincompress=threshold={_DUCK_THRESHOLD}:"
                    f"ratio={_DUCK_RATIO}:attack={_DUCK_ATTACK_MS}:release={_DUCK_RELEASE_MS}[bgm_ducked]"
                )
                chains.append(
                    "[voice_raw][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=0[a_out]"
                )
            else:
                chains.append(
                    "[voice_raw][bgm_trim]amix=inputs=2:duration=first:dropout_transition=0[a_out]"
                )
            argv_inputs.extend(["-stream_loop", "-1", "-i", bgm_path or ""])
        else:
            concat_inputs = "".join(f"[v{i}][a{i}]" for i in range(n))
            chains.append(f"{concat_inputs}concat=n={n}:v=1:a=1[v_out][a_out]")

        filter_complex = ";".join(chains)
        logger.debug("filter_complex length=%d chars", len(filter_complex))

        return [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "warning",
            "-y",
            *argv_inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[v_out]",
            "-map",
            "[a_out]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            output_path,
        ]
