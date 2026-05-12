"""Montagem de vídeo com clipes de stock (MoviePy), espelhando o fluxo de imagens."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import socket
import tempfile
import shutil
import subprocess
import uuid
from collections.abc import Awaitable
from io import BytesIO
from typing import Callable, Iterable, List, Optional

import aiohttp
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
    _choose_scene_effect,
    _create_synced_scene,
    _make_dust_overlay_clip,
    _validate_position,
    _write_videofile,
)

logger = logging.getLogger(__name__)


def hybrid_scene_uses_stock_clips(scene_index_1based: int) -> bool:
    """
    Padrão «stock / imagem» por cena (1-based): ímpares → clipes stock; pares → imagem do JSON (IA ou URL).
    Alinha à prática de misturar biblioteca stock com geração para variar a narrativa visual.
    """
    return scene_index_1based % 2 == 1

# Download em chunks: evita carregar o MP4/MOV inteiro em RAM (``r.content`` + OOM / SIGKILL no Celery).
_STOCK_DL_CHUNK = max(64 * 1024, int(os.getenv("STOCK_BROLL_DOWNLOAD_CHUNK_BYTES") or (1024 * 1024)))


def _stock_download_http_timeout() -> httpx.Timeout:
    """Timeout por pedido ao descarregar stock (stream); read alto evita ReadTimeout em ficheiros grandes/CDN lentos."""
    try:
        read_s = float(os.getenv("STOCK_BROLL_DOWNLOAD_READ_TIMEOUT_SECONDS") or "1200")
    except ValueError:
        read_s = 1200.0
    try:
        connect_s = float(os.getenv("STOCK_BROLL_DOWNLOAD_CONNECT_TIMEOUT_SECONDS") or "60")
    except ValueError:
        connect_s = 60.0
    read_s = max(30.0, read_s)
    connect_s = max(5.0, connect_s)
    return httpx.Timeout(connect=connect_s, read=read_s, write=connect_s, pool=connect_s)


def _stock_download_max_retries() -> int:
    try:
        return max(1, min(10, int(os.getenv("STOCK_BROLL_DOWNLOAD_MAX_RETRIES") or "3")))
    except ValueError:
        return 3


def _stock_download_aio_ipv4_fallback_enabled() -> bool:
    raw = (os.getenv("STOCK_BROLL_DOWNLOAD_AIO_IPV4_FALLBACK") or "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


async def _download_stock_via_aiohttp_ipv4(url: str, dest: str, timeout: httpx.Timeout) -> None:
    """
    Fallback quando httpx falha ao ligar ao destino final (ex.: 302 Vimeo → CDN).
    Em Docker, ``ConnectError: All connection attempts failed`` costuma ser IPv6/happy-eyeballs;
    ``aiohttp`` com ``family=AF_INET`` força só IPv4.
    """
    aio_t = aiohttp.ClientTimeout(
        sock_connect=timeout.connect,
        sock_read=timeout.read,
        total=None,
    )
    connector = aiohttp.TCPConnector(family=socket.AF_INET, ssl=True, force_close=True)
    async with aiohttp.ClientSession(timeout=aio_t, connector=connector) as session:
        async with session.get(url, allow_redirects=True) as resp:
            resp.raise_for_status()
            with open(dest, "wb") as f:
                async for chunk in resp.content.iter_chunked(_STOCK_DL_CHUNK):
                    f.write(chunk)


def _stock_preprocess_config() -> tuple[str, int]:
    """(modo, min_mb). modo: off | always | auto — auto pré-processa se ficheiro >= min_mb."""
    raw = (os.getenv("STOCK_BROLL_FFMPEG_PREPROCESS") or "auto").strip().lower()
    try:
        min_mb = max(0, int(os.getenv("STOCK_BROLL_PREPROCESS_MIN_MB") or "80"))
    except ValueError:
        min_mb = 80
    if raw in ("0", "false", "no", "off"):
        return "off", min_mb
    if raw in ("1", "true", "yes", "on", "always"):
        return "always", min_mb
    return "auto", min_mb


def _stock_file_needs_preprocess(size_bytes: int) -> bool:
    mode, min_mb = _stock_preprocess_config()
    if mode == "off":
        return False
    if mode == "always":
        return True
    return size_bytes >= min_mb * 1024 * 1024


def _ffmpeg_binary() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    w = shutil.which("ffmpeg")
    return w or "ffmpeg"


def _ffmpeg_slim_stock_for_moviepy(
    src: str,
    out: str,
    *,
    max_seconds: float,
    width: int,
    height: int,
) -> None:
    """Recorta no tempo e encaixa em WxH (cover) com libx264 — ficheiro mais leve para o MoviePy."""
    ff = _ffmpeg_binary()
    vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    th_raw = (os.getenv("STOCK_BROLL_FFMPEG_THREADS") or "2").strip() or "2"
    try:
        th_n = max(1, min(8, int(th_raw)))
    except ValueError:
        th_n = 2
    cmd = [
        ff,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        str(th_n),
        "-i",
        src,
        "-t",
        f"{max(0.5, float(max_seconds)):.2f}",
        "-an",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        out,
    ]
    subprocess.run(cmd, check=True, timeout=900)


def _prepare_downloaded_stock_file(
    downloaded: str,
    output_dir: str,
    *,
    scene_seconds: float,
    resolution: tuple[int, int],
) -> str:
    """Caminho final para abrir no MoviePy: pode ser o original ou um MP4 slim gerado por FFmpeg."""
    try:
        sz = os.path.getsize(downloaded)
    except OSError:
        return downloaded
    if not _stock_file_needs_preprocess(sz):
        return downloaded
    slim = os.path.join(output_dir, f"stock_slim_{uuid.uuid4().hex}.mp4")
    w, h = resolution
    try:
        cap = float(os.getenv("STOCK_BROLL_PREPROCESS_MAX_SECONDS") or "90")
    except ValueError:
        cap = 90.0
    cap = max(5.0, min(cap, 600.0))
    tmax = min(max(0.05, float(scene_seconds)) + 4.0, cap)
    try:
        _ffmpeg_slim_stock_for_moviepy(
            downloaded, slim, max_seconds=tmax, width=w, height=h
        )
    except Exception as exc:
        logger.warning(
            "Stock B-roll: pré-processamento FFmpeg falhou (%s); uso ficheiro original.",
            exc,
        )
        try:
            if os.path.isfile(slim):
                os.remove(slim)
        except OSError:
            pass
        return downloaded
    try:
        os.remove(downloaded)
    except OSError as exc:
        logger.debug("Stock B-roll: não removi original após slim: %s", exc)
    logger.info(
        "Stock B-roll: pré-processado com FFmpeg (~%d MB → slim) para reduzir RAM no MoviePy.",
        sz // (1024 * 1024),
    )
    return slim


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
    timeout = _stock_download_http_timeout()
    attempts = _stock_download_max_retries()
    last_exc: BaseException | None = None
    for attempt in range(1, attempts + 1):
        if attempt > 1 and os.path.isfile(dest):
            try:
                os.remove(dest)
            except OSError:
                pass
        try:
            async with client.stream(
                "GET", url, timeout=timeout, follow_redirects=True
            ) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    async for chunk in r.aiter_bytes(chunk_size=_STOCK_DL_CHUNK):
                        f.write(chunk)
            last_exc = None
            break
        except (
            httpx.ReadTimeout,
            httpx.ConnectTimeout,
            httpx.WriteTimeout,
            httpx.ConnectError,
        ) as exc:
            last_exc = exc
            if attempt >= attempts:
                break
            wait = min(60.0, 2.0 ** (attempt - 1))
            logger.warning(
                "Stock B-roll: rede lenta, timeout ou falha de ligação ao descarregar "
                "(tentativa %d/%d, nova tentativa em %.0fs): %s",
                attempt,
                attempts,
                wait,
                exc,
            )
            await asyncio.sleep(wait)

    if last_exc is not None:
        use_fallback = _stock_download_aio_ipv4_fallback_enabled() and isinstance(
            last_exc, (httpx.ConnectError, httpx.ConnectTimeout)
        )
        if use_fallback:
            if os.path.isfile(dest):
                try:
                    os.remove(dest)
                except OSError:
                    pass
            logger.warning(
                "Stock B-roll: httpx não conseguiu ligar ao CDN após %d tentativas (%s); "
                "a tentar descarga só-IPv4 (aiohttp).",
                attempts,
                last_exc,
            )
            try:
                await _download_stock_via_aiohttp_ipv4(url, dest, timeout)
            except Exception as fallback_exc:
                raise last_exc from fallback_exc
        else:
            raise last_exc

    sz = os.path.getsize(dest)
    if sz >= 250 * 1024 * 1024:
        logger.warning(
            "Stock B-roll: ficheiro descarregado grande (~%d MB). MoviePy+encode pode exigir "
            "``VIDEO_WORKER_MEM_LIMIT`` mais alto ou clipes mais curtos; SIGKILL no worker costuma ser OOM.",
            sz // (1024 * 1024),
        )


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
                                f"Sem clipe de stock para a busca {query!r}. {provider.render_stock_unavailable_hint()}"
                            )
                        dest = os.path.join(
                            output_dir,
                            f"stock_dl_{uuid.uuid4().hex}.mp4",
                        )
                        await _download_stock_file(client, str(meta["url"]), dest)
                        dest = _prepare_downloaded_stock_file(
                            dest,
                            output_dir,
                            scene_seconds=float(element.duration),
                            resolution=resolution,
                        )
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
                                f"Sem clipe de stock para a pesquisa {query!r}. {provider.render_stock_unavailable_hint()}"
                            )
                        dest = os.path.join(output_dir, f"stock_dl_{uuid.uuid4().hex}.mp4")
                        try:
                            await _download_stock_file(client, str(meta["url"]), dest)
                            dest = _prepare_downloaded_stock_file(
                                dest,
                                output_dir,
                                scene_seconds=duration_actual,
                                resolution=resolution,
                            )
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


async def build_videos_from_groups_stock_hybrid_synced_audio(
    groups: Iterable[Group],
    output_dir: str,
    audio_path: str,
    provider: StockBrollProvider,
    *,
    image_fetcher: Callable[[httpx.AsyncClient, str], Awaitable[BytesIO]],
    output_file_base: str = "output_video",
    fps: int = BASE_RENDER_FPS,
    crossfade: bool = False,
    progress_callback: Optional[Callable[[int], None]] = None,
) -> List[str]:
    """
    Áudio mestre: alterna por **cena** (1-based) entre clipe stock (ímpar) e imagem do JSON com Ken Burns (par).
    Elementos ``type: video`` usam sempre o MP4 indicado em ``src`` (sem alternância por índice).
    """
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
                group_video_temps: list[str] = []

                scene_ord = 0
                for scene in group.scenes:
                    scene_ord += 1
                    use_stock = hybrid_scene_uses_stock_clips(scene_ord)

                    if start_sec >= audio.duration:
                        break

                    for element in scene.elements:
                        if element.type not in ("image", "video"):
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

                        try:
                            if element.type == "video":
                                video_bytes = await image_fetcher(client, element.src)
                                vhash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                                with tempfile.NamedTemporaryFile(
                                    suffix=f"_{vhash}.mp4",
                                    delete=False,
                                    dir=None,
                                ) as tmp_file:
                                    tmp_file.write(video_bytes.getvalue())
                                    temp_path = tmp_file.name
                                group_video_temps.append(temp_path)
                                clip = _scene_clip_from_stock_synced(temp_path, segment, resolution)
                                scene_clips_list.append(clip)
                            elif use_stock:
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
                                        f"Sem clipe de stock para a pesquisa {query!r} (modo híbrido, cena stock). "
                                        f"{provider.render_stock_unavailable_hint()}"
                                    )
                                dest = os.path.join(output_dir, f"stock_dl_{uuid.uuid4().hex}.mp4")
                                await _download_stock_file(client, str(meta["url"]), dest)
                                dest = _prepare_downloaded_stock_file(
                                    dest,
                                    output_dir,
                                    scene_seconds=duration_actual,
                                    resolution=resolution,
                                )
                                group_stock_files.append(dest)
                                clip = _scene_clip_from_stock_synced(dest, segment, resolution)
                                scene_clips_list.append(clip)
                            else:
                                image_bytes = await image_fetcher(client, element.src)
                                image_hash = hashlib.md5(element.src.encode("utf-8")).hexdigest()  # noqa: S324
                                with tempfile.NamedTemporaryFile(
                                    suffix=f"_{image_hash}.png",
                                    delete=False,
                                    dir=None,
                                ) as tmp_file:
                                    tmp_file.write(image_bytes.getvalue())
                                    temp_path = tmp_file.name
                                try:
                                    position = _validate_position(element.position)
                                    seed = int(
                                        hashlib.md5(
                                            f"{group_idx}|{scene_ord}|{element.src}".encode("utf-8")
                                        ).hexdigest(),
                                        16,
                                    )
                                    effect_type = _choose_scene_effect(seed)
                                    clip = _create_synced_scene(
                                        temp_path,
                                        segment,
                                        position,
                                        element.zoom,
                                        resolution,
                                        effect_type=effect_type,
                                        seed=seed,
                                    )
                                    scene_clips_list.append(clip)
                                finally:
                                    try:
                                        os.remove(temp_path)
                                    except OSError:
                                        pass
                        except Exception:
                            try:
                                segment.close()
                            except Exception:
                                pass
                            raise

                        start_sec = end_sec

                global_start_sec = start_sec

                if not scene_clips_list:
                    for p in group_stock_files + group_video_temps:
                        try:
                            if os.path.isfile(p):
                                os.remove(p)
                        except OSError:
                            pass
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
                for p in group_stock_files + group_video_temps:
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
