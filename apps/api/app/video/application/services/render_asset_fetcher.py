"""
Materializa paths remotos ou relativos para ficheiros locais no work_dir do worker (staging).

HTTP(S) → download; ``r2://<chave>`` → R2 (qualquer asset sob ``tubequant/``); paths locais;
áudio: narração rel + R2; vídeo: ficheiro gerado (mesma regra que ``get_generated_video_content``) + R2.
"""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal, Optional
from urllib.request import Request, urlopen

from app.schemas.render import RenderSegment
from app.services.generated_narration_storage import get_narration_bytes_from_r2
from app.services.generated_video_storage import (
    get_generated_video_content,
    get_r2_object_bytes_by_key,
)

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT_SEC = 120
_DEFAULT_AUDIO_EXT = ".mp3"
_DEFAULT_VIDEO_EXT = ".mp4"

AssetKind = Literal["audio", "video"]


def _is_http(url: str) -> bool:
    u = (url or "").strip().lower()
    return u.startswith("http://") or u.startswith("https://")


def _suffix_from_path_or_url(path: str, fallback: str) -> str:
    p = (path or "").strip().split("?")[0]
    base = os.path.basename(p)
    if "." in base:
        return "." + base.rsplit(".", 1)[-1].lower()
    return fallback


def _download_http(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "TubeQuantStitch/1.0"})
    with urlopen(req, timeout=_DOWNLOAD_TIMEOUT_SEC) as resp:
        data = resp.read()
    dest.write_bytes(data)


def _parse_r2_uri(src: str) -> Optional[str]:
    """``r2://tubequant/...`` → chave completa no bucket (sem bucket name no URI)."""
    s = (src or "").strip()
    if not s.lower().startswith("r2://"):
        return None
    rest = s[5:].lstrip("/")
    return rest if rest else None


def _resolve_existing_local(path_str: str) -> Optional[str]:
    raw = (path_str or "").strip()
    if not raw:
        return None
    if os.path.isfile(raw):
        return os.path.abspath(raw)
    norm = raw.replace("\\", "/").lstrip("/")
    if ".." in norm.split("/"):
        return None
    audio_root = os.path.abspath("storage/audio")
    cand = os.path.abspath(os.path.join(audio_root, norm))
    if cand.startswith(audio_root) and os.path.isfile(cand):
        return cand
    vid_root = os.path.abspath("storage")
    cand2 = os.path.abspath(os.path.join(vid_root, norm))
    if cand2.startswith(vid_root) and os.path.isfile(cand2):
        return cand2
    return None


def _write_bytes(dest: Path, data: bytes) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return str(dest.resolve())


def materialize_source_to_file(
    src: str,
    dest: Path,
    *,
    user_id: str,
    asset_kind: AssetKind = "audio",
) -> str:
    """
    Escreve o conteúdo em ``dest`` e devolve o path absoluto.

    Ordem: HTTP(S) → ``r2://`` (chave ``tubequant/...``) → disco sob ``storage/`` →
    narração R2 (só áudio, path relativo) → vídeo gerado por ``video_id`` (só vídeo, basename).
    """
    if _is_http(src):
        _download_http(src, dest)
        return str(dest.resolve())

    r2_key = _parse_r2_uri(src)
    if r2_key:
        data = get_r2_object_bytes_by_key(r2_key)
        if data:
            return _write_bytes(dest, data)
        raise ValueError(f"R2: objecto não encontrado ou prefixo inválido: {src[:200]}")

    local = _resolve_existing_local(src)
    if local:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local, dest)
        return str(dest.resolve())

    if asset_kind == "audio":
        norm = src.replace("\\", "/").lstrip("/")
        if ".." not in norm.split("/"):
            data = get_narration_bytes_from_r2(user_id, norm)
            if data:
                return _write_bytes(dest, data)

    if asset_kind == "video":
        vid = (src or "").strip()
        if vid and "/" not in vid and "\\" not in vid:
            got = get_generated_video_content(vid, user_id)
            if got:
                data, _mt = got
                return _write_bytes(dest, data)

    raise ValueError(f"Não foi possível resolver o asset: {src[:180]}")


def stage_segments_for_render(
    segments: list[RenderSegment],
    work_dir: str,
    *,
    user_id: str,
    max_workers: int = 8,
) -> list[RenderSegment]:
    """
    Para cada beat (ordem na lista), materializa o visual em ``beat_XXX_visual.*``.

    Áudio: todas as fontes distintas em ``audio_path`` são descarregadas **uma vez** para
    ``shared_audio_<hash>.*`` e reutilizadas (vários beats com a mesma narração longa).
    """
    root = Path(work_dir)
    root.mkdir(parents=True, exist_ok=True)

    unique_audio_sources = list(dict.fromkeys(s.audio_path for s in segments))
    audio_to_local: dict[str, str] = {}
    for src in unique_audio_sources:
        a_ext = _suffix_from_path_or_url(src, _DEFAULT_AUDIO_EXT)
        h = hashlib.sha256(src.encode("utf-8")).hexdigest()[:20]
        dest = root / f"shared_audio_{h}{a_ext}"
        audio_to_local[src] = materialize_source_to_file(
            src,
            dest,
            user_id=user_id,
            asset_kind="audio",
        )

    def _one(order: int, seg: RenderSegment) -> RenderSegment:
        v_ext = _suffix_from_path_or_url(seg.visual_path, ".jpg" if seg.asset_type == "image" else _DEFAULT_VIDEO_EXT)
        v_dest = root / f"beat_{order:03d}_visual{v_ext}"

        a_local = audio_to_local[seg.audio_path]
        materialize_source_to_file(
            seg.visual_path,
            v_dest,
            user_id=user_id,
            asset_kind="video",
        )
        return RenderSegment(
            seg.index,
            a_local,
            str(v_dest.resolve()),
            seg.duration_sec,
            seg.asset_type,
            subtitle_text=seg.subtitle_text,
            subtitle_cues=seg.subtitle_cues,
            audio_start_sec=float(seg.audio_start_sec or 0.0),
        )

    n = len(segments)
    workers = max(1, min(max_workers, n))
    if workers == 1 or n == 1:
        return [_one(i, segments[i]) for i in range(n)]

    out: list[Optional[RenderSegment]] = [None] * n
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_one, i, segments[i]): i for i in range(n)}
        for fut in as_completed(futs):
            i = futs[fut]
            out[i] = fut.result()
    return [s for s in out if s is not None]


def fetch_bgm(source: str, work_dir: str, *, user_id: str) -> str:
    """
    Descarrega / copia a trilha para ``work_dir`` antes do FFmpeg (HTTP(S), ``r2://``, disco, narração R2).

    O ficheiro fica com prefixo ``bgm_track`` para não colidir com ``beat_*`` dos segmentos.
    """
    root = Path(work_dir)
    root.mkdir(parents=True, exist_ok=True)
    ext = _suffix_from_path_or_url(source, _DEFAULT_AUDIO_EXT)
    dest = root / f"bgm_track{ext}"
    return materialize_source_to_file(
        source.strip(),
        dest,
        user_id=user_id,
        asset_kind="audio",
    )
