"""Montagem de vídeo com clipes de stock (MoviePy), espelhando o fluxo de imagens."""

from __future__ import annotations

import logging
import os
import re
import uuid
from typing import Callable, Iterable, List, Optional

import httpx
from moviepy.editor import (  # type: ignore
    AudioFileClip,
    CompositeVideoClip,
    VideoFileClip,
    concatenate_videoclips,
    vfx,
)
from moviepy.video.compositing.transitions import crossfadein, crossfadeout

from app.video.domain import Group, ImageElement
from app.video.infrastructure.stock_broll_provider import StockBrollProvider
from app.video.infrastructure.moviepy_video_builder import (
    BASE_RENDER_FPS,
    CROSSFADE_DURATION,
    ENABLE_DUST_OVERLAY,
    RESOLUTION_MAP,
    _make_dust_overlay_clip,
    _write_videofile,
)

logger = logging.getLogger(__name__)


def max_source_duration_for_scene(scene_seconds: float) -> float:
    """
    Teto para a duração do clipe nos metadados da API (s): min(teto global, max(cena+buffer, piso)).

    Cenas curtas: sem piso, ``min(cap, cena+buffer)`` fica tão baixo (ex. 6s) que o Pexels/Pixabay
    devolvem 200 mas **todos** os hits são descartados (durações típicas 10–60s no JSON).
    No timeline usa-se só o troço da cena (subclip no MoviePy); o teto serve para não preferir
    assets de 50s+ quando o cap global é baixo.
    """
    cap = float(os.getenv("STOCK_BROLL_MAX_SOURCE_DURATION_SECONDS") or 18.0)
    buf = float(os.getenv("STOCK_BROLL_SOURCE_DURATION_BUFFER_SECONDS") or 4.0)
    search_floor = float(os.getenv("STOCK_BROLL_MIN_SEARCH_MAX_DURATION_SECONDS") or 12.0)
    cap = max(3.0, cap)
    buf = max(0.0, buf)
    search_floor = max(2.0, min(search_floor, cap))
    need = float(scene_seconds) + buf
    effective = max(need, search_floor)
    return max(2.0, min(cap, effective))


_FALLBACK_STOCK_QUERY = "cinematic nature documentary b-roll"

# Evita usar como "termo" paths do Kit com UUIDs/hex (Pexels devolve hits aleatórios + ficheiros 4K enormes).
_UUID_IN_TEXT_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.I,
)
_HEX_WORD_RE = re.compile(r"^[0-9a-f]{8,}$", re.I)

# Remove sufixos típicos de prompts de imagem (stock APIs funcionam melhor com frases curtas).
_FLUFF_TAIL_RE = re.compile(
    r"[,\s]+(?:8k|4k|uhd)\s+resolution[.\s,]*|"
    r"[,\s]+cinematic\s+lighting[.\s,]*|"
    r"[,\s]+dramatic\s+contrast[.\s,]*|"
    r"[,\s]+photorealistic[.\s,]*|"
    r"[,\s]+dark\s+tech\s+aesthetic[.\s,]*|"
    r"[,\s]+balanced\s+cool\s+blue\s+and\s+cyan\s+accent\s+lighting[.\s,]*|"
    r"[,\s]+subtle\s+emerald\s+green\s+neon\s+accents[^.]*",
    re.I,
)


def _slug_is_id_garbage(slug: str) -> bool:
    s = (slug or "").strip().lower()
    if len(s) < 4:
        return True
    if _UUID_IN_TEXT_RE.search(s):
        return True
    tokens = [t for t in re.split(r"\s+", s) if t]
    hexish = sum(1 for t in tokens if _HEX_WORD_RE.match(t))
    if hexish >= 2:
        return True
    if "scene" in s and hexish >= 1:
        return True
    # Pouquíssimas vogais → não parece linguagem natural para stock
    vowels = sum(1 for c in s if c in "aeiou")
    if len(s) > 20 and vowels < 3:
        return True
    return False


def compact_stock_query_for_api(text: str, max_len: int = 220) -> str:
    """Encurta e limpa prompt B-roll longo para termos de pesquisa nas APIs stock."""
    s = re.sub(r"\s+", " ", (text or "").strip())
    if not s:
        return s
    for _ in range(6):
        t = _FLUFF_TAIL_RE.sub(" ", s)
        t = re.sub(r"\s+", " ", t).strip(" ,.")
        if t == s:
            break
        s = t
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return (cut.strip(" ,.") or s[:max_len]).strip()


def stock_search_query_for_element(element: ImageElement) -> str:
    if (element.stock_query or "").strip():
        raw = element.stock_query.strip()
        return compact_stock_query_for_api(raw)
    src = (element.src or "").strip()
    if src and not src.startswith("http") and not src.startswith("/api/"):
        chunk = src[:200]
        if _slug_is_id_garbage(chunk):
            return _FALLBACK_STOCK_QUERY
        return compact_stock_query_for_api(chunk)
    if "/" in src:
        base = src.rstrip("/").split("/")[-1]
        base = (base.split("?")[0] or "").strip()
        if base and "." in base:
            base = base.rsplit(".", 1)[0]
        slug = re.sub(r"[-_]+", " ", base).strip()
        if len(slug) > 2 and not _slug_is_id_garbage(slug):
            return compact_stock_query_for_api(slug[:400])
    return _FALLBACK_STOCK_QUERY


def _orientation_for_resolution(resolution: tuple[int, int]) -> str:
    w, h = resolution
    return "portrait" if h > w else "landscape"


def _fit_stock_duration(clip: VideoFileClip, target: float) -> VideoFileClip:
    d = max(0.05, float(clip.duration or 0.05))
    t = max(0.05, float(target))
    if d >= t - 1e-3:
        return clip.subclip(0, t)
    return clip.fx(vfx.loop, duration=t + 0.05).subclip(0, t)


def _resize_cover(clip: VideoFileClip, size: tuple[int, int]) -> VideoFileClip:
    w_out, h_out = size
    w_in, h_in = clip.size
    scale = max(w_out / max(w_in, 1), h_out / max(h_in, 1))
    nw, nh = max(1, int(w_in * scale)), max(1, int(h_in * scale))
    resized = clip.resize((nw, nh))
    return resized.crop(
        x_center=nw / 2,
        y_center=nh / 2,
        width=w_out,
        height=h_out,
    )


def _scene_clip_from_stock_file(path: str, duration: float, resolution: tuple[int, int]) -> VideoFileClip:
    base = VideoFileClip(path, audio=False)
    try:
        inner = _fit_stock_duration(base, duration)
        inner = _resize_cover(inner, resolution)
        return inner.set_duration(duration)
    except Exception:
        try:
            base.close()
        except Exception:
            pass
        raise


def _scene_clip_from_stock_synced(
    path: str,
    audio_segment: AudioFileClip,
    resolution: tuple[int, int],
) -> VideoFileClip:
    duration = max(0.05, float(audio_segment.duration or 0.05))
    base = VideoFileClip(path, audio=False)
    try:
        inner = _fit_stock_duration(base, duration)
        inner = _resize_cover(inner, resolution)
        return inner.set_duration(duration).set_audio(audio_segment)
    except Exception:
        try:
            base.close()
        except Exception:
            pass
        raise


async def _download_stock_file(
    client: httpx.AsyncClient,
    url: str,
    dest: str,
) -> None:
    r = await client.get(url, timeout=180.0, follow_redirects=True)
    r.raise_for_status()
    with open(dest, "wb") as f:
        f.write(r.content)


async def build_videos_from_groups_stock(
    groups: Iterable[Group],
    output_dir: str,
    provider: StockBrollProvider,
    output_file_base: str = "output_video",
    fps: int = BASE_RENDER_FPS,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> List[str]:
    os.makedirs(output_dir, exist_ok=True)
    output_files: List[str] = []

    async with httpx.AsyncClient() as client:
        stock_pick_seq = 0
        for group_idx, group in enumerate(groups, start=1):
            resolution = RESOLUTION_MAP.get(group.resolution, (1920, 1080))
            orientation = _orientation_for_resolution(resolution)
            all_scene_clips: list[VideoFileClip] = []
            cleanup_paths: list[str] = []

            try:
                for scene in group.scenes:
                    scene_clips: list[VideoFileClip] = []
                    for element in scene.elements:
                        if element.type != "image":
                            continue
                        query = stock_search_query_for_element(element)
                        meta = await provider.find_download_url(
                            client,
                            query,
                            orientation=orientation,
                            min_width=min(1280, resolution[0]),
                            min_height=min(720, resolution[1]),
                            min_duration=2.0,
                            max_source_duration=max_source_duration_for_scene(float(element.duration)),
                            stock_pick_offset=stock_pick_seq,
                        )
                        stock_pick_seq += 1
                        if not meta or not meta.get("url"):
                            raise RuntimeError(
                                f"Sem clipe de stock para a busca {query!r}. "
                                "Verifique PEXELS_API_KEY, PIXABAY_API_KEY ou Vecteezy (VECTEEZY_ACCOUNT_ID + VECTEEZY_API_KEY)."
                            )
                        dest = os.path.join(
                            output_dir,
                            f"stock_dl_{uuid.uuid4().hex}.mp4",
                        )
                        await _download_stock_file(client, str(meta["url"]), dest)
                        cleanup_paths.append(dest)
                        clip = _scene_clip_from_stock_file(
                            dest,
                            float(element.duration),
                            resolution,
                        )
                        scene_clips.append(clip)

                    if scene_clips:
                        all_scene_clips.append(
                            concatenate_videoclips(scene_clips, method="compose")
                        )

                if not all_scene_clips:
                    continue

                final_video = concatenate_videoclips(all_scene_clips, method="compose")
                if ENABLE_DUST_OVERLAY:
                    dust = _make_dust_overlay_clip(
                        duration=float(getattr(final_video, "duration", 0.0) or 0.0),
                        resolution=resolution,
                        seed=group_idx * 1337 + 7,
                        overlay_loop_duration=5.0,
                        intensity=0.12,
                    )
                    final_video = CompositeVideoClip([final_video, dust], size=resolution)

                output_path = os.path.join(output_dir, f"{output_file_base}_{group_idx}.mp4")
                _write_videofile(final_video, output_path, fps=fps, progress_callback=progress_callback)
                output_files.append(os.path.abspath(output_path))
            finally:
                for c in all_scene_clips:
                    try:
                        c.close()
                    except Exception:
                        pass
                for p in cleanup_paths:
                    try:
                        os.remove(p)
                    except OSError:
                        pass

    return output_files


async def build_videos_from_groups_stock_synced_audio(
    groups: Iterable[Group],
    output_dir: str,
    audio_path: str,
    provider: StockBrollProvider,
    output_file_base: str = "output_video",
    fps: int = BASE_RENDER_FPS,
    crossfade: bool = False,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> List[str]:
    os.makedirs(output_dir, exist_ok=True)
    output_files: List[str] = []

    audio = AudioFileClip(audio_path)
    try:
        async with httpx.AsyncClient() as client:
            global_start_sec = 0.0
            stock_pick_seq = 0
            for group_idx, group in enumerate(groups, start=1):
                resolution = RESOLUTION_MAP.get(group.resolution, (1920, 1080))
                orientation = _orientation_for_resolution(resolution)
                start_sec = global_start_sec
                scene_clips_list: list[VideoFileClip] = []
                group_stock_files: list[str] = []

                for scene in group.scenes:
                    if start_sec >= audio.duration:
                        break
                    for element in scene.elements:
                        if element.type != "image":
                            continue
                        end_sec = start_sec + float(element.duration)
                        seg_end = min(end_sec, audio.duration) if audio.duration else end_sec
                        if start_sec >= seg_end:
                            start_sec = end_sec
                            continue
                        segment = audio.subclip(start_sec, seg_end)
                        duration_actual = float(segment.duration)
                        if duration_actual <= 0:
                            segment.close()
                            start_sec = end_sec
                            continue

                        query = stock_search_query_for_element(element)
                        meta = await provider.find_download_url(
                            client,
                            query,
                            orientation=orientation,
                            min_width=min(1280, resolution[0]),
                            min_height=min(720, resolution[1]),
                            min_duration=1.5,
                            max_source_duration=max_source_duration_for_scene(duration_actual),
                            stock_pick_offset=stock_pick_seq,
                        )
                        stock_pick_seq += 1
                        if not meta or not meta.get("url"):
                            segment.close()
                            raise RuntimeError(
                                f"Sem clipe de stock para a pesquisa {query!r}. "
                                "Com «só vídeo IA», Pixabay e Vecteezy filtram por IA. Na Vecteezy a listagem usa por defeito "
                                "``duration=2_120`` e ``orientation=horizontal`` (como o site 0:02–2:00 e 16:9); "
                                "``STOCK_BROLL_VECTEEZY_SEARCH_DURATION=omit`` remove o filtro de duração. "
                                "Use um stock_query mais curto ou genérico, ou desative o filtro só-IA no admin. "
                                "Confira chaves no admin (Stock / Vídeo) e variáveis do Celery."
                            )
                        dest = os.path.join(output_dir, f"stock_dl_{uuid.uuid4().hex}.mp4")
                        try:
                            await _download_stock_file(client, str(meta["url"]), dest)
                            group_stock_files.append(dest)
                            clip = _scene_clip_from_stock_synced(dest, segment, resolution)
                            scene_clips_list.append(clip)
                        except Exception:
                            try:
                                segment.close()
                            except Exception:
                                pass
                            if os.path.isfile(dest):
                                try:
                                    os.remove(dest)
                                except OSError:
                                    pass
                            raise

                        start_sec = end_sec

                global_start_sec = start_sec

                if not scene_clips_list:
                    continue

                if crossfade and len(scene_clips_list) > 1:
                    d = CROSSFADE_DURATION
                    faded = []
                    for c in scene_clips_list:
                        faded.append(c.fx(crossfadeout, d).fx(crossfadein, d))
                    final_video = concatenate_videoclips(faded, padding=-d)
                else:
                    final_video = concatenate_videoclips(scene_clips_list, method="compose")

                if ENABLE_DUST_OVERLAY:
                    dust = _make_dust_overlay_clip(
                        duration=float(getattr(final_video, "duration", 0.0) or 0.0),
                        resolution=resolution,
                        seed=group_idx * 1337 + 7,
                        overlay_loop_duration=5.0,
                        intensity=0.12,
                    )
                    final_video = CompositeVideoClip([final_video, dust], size=resolution)

                output_path = os.path.join(output_dir, f"{output_file_base}_{group_idx}.mp4")
                _write_videofile(final_video, output_path, fps=fps, progress_callback=progress_callback)
                output_files.append(os.path.abspath(output_path))

                for c in scene_clips_list:
                    try:
                        c.close()
                    except Exception:
                        pass
                for p in group_stock_files:
                    try:
                        if os.path.isfile(p):
                            os.remove(p)
                    except OSError:
                        pass
    finally:
        try:
            audio.close()
        except Exception:
            pass

    return output_files
