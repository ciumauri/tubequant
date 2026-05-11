"""
Duração de ficheiros media via ffprobe (alinhado ao bundle imageio-ffmpeg da API de áudio).
"""

from __future__ import annotations

import logging
import os
import subprocess
from typing import Optional

logger = logging.getLogger(__name__)


def get_ffprobe_exe() -> str:
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        d = os.path.dirname(ffmpeg)
        name = "ffprobe.exe" if os.name == "nt" else "ffprobe"
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate):
            return candidate
    except Exception:
        pass
    return "ffprobe"


def ffprobe_media_duration_sec(path: str) -> Optional[float]:
    """
    Duração em segundos (format ou stream v:0). None se o ficheiro não existir ou o parse falhar.
    """
    if not path or not os.path.isfile(path):
        return None
    ffprobe = get_ffprobe_exe()
    for args in (
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
    ):
        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode != 0:
                continue
            line = (result.stdout or "").strip().split("\n")[0].strip()
            if not line or line == "N/A":
                continue
            return float(line)
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            logger.debug("ffprobe_media_duration_sec falhou (%s): %s", path, e)
            continue
    return None
