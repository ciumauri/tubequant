"""Geração de imagem e vídeo no meta.ai via Playwright (UI)."""

from __future__ import annotations

import asyncio
import errno
import logging
import os
import re
import sys
import tempfile
import time
from typing import Any, Literal

import httpx

from app.integrations.meta_ai_playwright.port import MetaStorageSink
from app.integrations.meta_ai_playwright.types import ResultadoMetaAi

logger = logging.getLogger(__name__)

MediaMode = Literal["Image", "Video"]


def _map_meta_ai_playwright_exception(exc: BaseException, *, operation: str) -> ResultadoMetaAi:
    """Traduz ``PermissionError``/EACCES ao ler ``storage_state`` em resposta estável para o Kit."""
    if isinstance(exc, PermissionError) or (
        isinstance(exc, OSError) and getattr(exc, "errno", None) == errno.EACCES
    ):
        logger.exception("Meta AI Playwright: permissão ao storage_state (%s)", operation)
        return ResultadoMetaAi(
            ok=False,
            erro_codigo="meta_ai_storage_state_permission",
            metadados={
                "detail": str(exc)[:500],
                "hint": (
                    "API e meta_ai_worker usam HOST_UID no docker-compose; o JSON de sessão e a pasta "
                    "`meta_ai` têm de ser legíveis por esse utilizador (evite ficheiros criados como root). "
                    "No host: sudo chown -R \"$USER:$USER\" apps/api/meta_ai && chmod 755 apps/api/meta_ai; "
                    "ou reenvie o ficheiro em Admin → Vídeo → Meta AI. Gravações pela API usam modo 640. "
                    "Ver docs/META_AI_PLAYWRIGHT_PROVIDER.md."
                ),
            },
        )
    logger.exception("Meta AI Playwright: falha em %s", operation)
    return ResultadoMetaAi(
        ok=False,
        erro_codigo="meta_ai_playwright_error",
        metadados={"detail": str(exc)[:500]},
    )


def _aspect_ratio_to_meta_label(aspect_ratio: str | None) -> str | None:
    if not aspect_ratio:
        return None
    x = aspect_ratio.replace(" ", "").lower()
    if x in ("16:9", "16/9", "landscape"):
        return "Landscape"
    if x in ("9:16", "9/16", "portrait"):
        return "Portrait"
    if x in ("1:1", "1/1", "square"):
        return "1:1"
    return None


def _explicit_meta_image_aspect_instruction(aspect_ratio: str | None) -> str:
    """
    Reforço em inglês no texto enviado ao compositor Meta (além do selector de proporção na UI).
    Ajuda quando o modelo ignora o controlo ou em lote rápido.
    """
    label = _aspect_ratio_to_meta_label(aspect_ratio)
    if label == "Landscape":
        return (
            "Strict image framing: 16:9 landscape (horizontal widescreen, width:height 16:9). "
            "Do not use 9:16 portrait or 1:1 square."
        )
    if label == "Portrait":
        return (
            "Strict image framing: 9:16 portrait (vertical tall frame, width:height 9:16). "
            "Do not use 16:9 landscape or 1:1 square."
        )
    if label == "1:1":
        return "Strict image framing: square 1:1 (equal width and height). Do not use 16:9 or 9:16."
    return ""


def _compose_meta_image_user_prompt(
    base_prompt: str,
    aspect_ratio: str | None,
    *,
    suffix: str,
) -> str:
    """Junta prompt do utilizador + instrução de proporção + sufixo opcional (settings/.env)."""
    base = (base_prompt or "").rstrip()
    explicit = _explicit_meta_image_aspect_instruction(aspect_ratio).strip()
    suf = (suffix or "").strip()
    parts: list[str] = [base] if base else []
    if explicit:
        parts.append(explicit)
    if suf:
        parts.append(suf)
    return "\n\n".join(parts) if parts else ""


def _media_mode_matches_trigger(txt: str, mode: MediaMode) -> bool:
    t = txt.lower()
    if mode == "Image":
        return "imagem" in t or bool(re.search(r"\bimage\b", t))
    return "vídeo" in t or bool(re.search(r"\bvideo\b", t))


def _media_dropdown_looks_like_mode_switch(txt: str) -> bool:
    t = txt.lower()
    return any(x in t for x in ("video", "vídeo", "image", "imagem"))


def _meta_trigger_text_looks_like_media_mode_only(text: str) -> bool:
    """Texto típico do 1.º select (Imagem/Vídeo sem proporção) — não usar para abrir o menu da proporção."""
    t = (text or "").strip().lower()
    if re.search(r"\d\s*:\s*\d", t):
        return False
    return bool(re.search(r"\b(image|imagem)\b", t, re.I) or re.search(r"\b(video|vídeo)\b", t, re.I))


def _aspect_ratio_option_patterns(label: str) -> list[re.Pattern[str]]:
    if label == "Landscape":
        return [
            re.compile(r"16\s*:\s*9"),
            re.compile(r"landscape|paisagem|horizontal", re.I),
        ]
    if label == "Portrait":
        return [
            re.compile(r"9\s*:\s*16"),
            re.compile(r"portrait|retrato|vertical", re.I),
        ]
    if label == "1:1":
        return [
            re.compile(r"1\s*:\s*1"),
            re.compile(r"square|quadrado", re.I),
        ]
    return [re.compile(re.escape(label), re.I)]


def _clamp_timeout_s(timeout_s: float, *, max_s: float) -> float:
    return max(30.0, min(float(timeout_s), max_s))


def _meta_ai_aspect_ratio_settle_s() -> float:
    """
    Pausa após escolher a proporção na UI Meta (antes do compositor / rádio «1»).
    Em lote («gerar todas as imagens») o estado React por vezes ainda está em 9:16 se avançarmos cedo.
    Override: ``META_AI_ASPECT_RATIO_SETTLE_S`` (segundos, típico 0,7–1,2).
    """
    raw = (os.environ.get("META_AI_ASPECT_RATIO_SETTLE_S") or "").strip() or "0.85"
    try:
        v = float(raw.replace(",", "."))
    except ValueError:
        v = 0.85
    return max(0.15, min(v, 4.0))


def _video_url_canonical(url: str) -> str:
    """Path do MP4 sem query/fragment — o fbcdn roda ``oh``/``oe`` e comparações por string falham."""
    u = (url or "").strip()
    if not u.startswith("http"):
        return ""
    h = u.find("#")
    if h != -1:
        u = u[:h]
    q = u.find("?")
    if q != -1:
        u = u[:q]
    return u


# Um elemento por tile (mesma ordem que querySelectorAll). Slot ainda sem src http fica "" —
# senão len(before) << nº de tiles e o primeiro URL "novo" no array é lazy-load de clip antigo.
_META_AI_COLLECT_VIDEO_SRCS_JS = """() => {
  const urls = [];
  for (const tile of document.querySelectorAll('div[data-testid="generated-video"]')) {
    let u = tile.getAttribute('data-video-url') || '';
    if (!u.startsWith('http')) {
      const vid = tile.querySelector('video');
      if (vid) u = vid.getAttribute('src') || '';
    }
    urls.push((u.startsWith('http') && u.length > 12) ? u : '');
  }
  return urls;
}"""

# Miniaturas novas por lote (Meta costuma devolver ~4 imagens por pedido).
_META_AI_COLLECT_NEW_IMAGE_BATCH_JS = """([beforeGen, beforeWide]) => {
  const genSet = new Set(beforeGen);
  const wideSet = new Set(beforeWide);
  const gen = [];
  for (const el of document.querySelectorAll('img[data-testid="generated-image"]')) {
    const s = el.getAttribute('src') || '';
    if (s.startsWith('http') && s.length > 12 && !genSet.has(s)) gen.push(s);
  }
  const wide = [];
  for (const el of document.querySelectorAll('img[src^="https://"]')) {
    const r = el.getBoundingClientRect();
    if (r.width < 100 || r.height < 100) continue;
    const s = el.getAttribute('src') || '';
    if (s.startsWith('http') && s.length > 12 && !wideSet.has(s)) wide.push(s);
  }
  return { gen, wide };
}"""


def _meta_ai_image_batch_pick_mode() -> str:
    raw = (os.environ.get("META_AI_IMAGE_BATCH_PICK") or "last").strip().lower()
    return raw if raw in ("first", "last") else "last"


def _meta_ai_image_batch_settle_s() -> float:
    try:
        return max(0.15, float((os.environ.get("META_AI_IMAGE_BATCH_SETTLE_S") or "0.9").strip() or "0.9"))
    except ValueError:
        return 0.9


def _meta_ai_video_pre_snapshot_settle_s() -> float:
    """Pausa inicial antes do primeiro scroll (mantida por compat.; a estabilização é o loop abaixo)."""
    try:
        return max(
            0.0,
            float((os.environ.get("META_AI_VIDEO_PRE_SNAPSHOT_SETTLE_S") or "1.75").strip() or "1.75"),
        )
    except ValueError:
        return 1.75


def _meta_ai_video_stabilize_rounds() -> int:
    """Rondas scroll+sleep até duas leituras iguais do feed (clips antigos com src carregado)."""
    try:
        return max(
            3,
            int((os.environ.get("META_AI_VIDEO_PRE_SNAPSHOT_STABILIZE_ROUNDS") or "15").strip() or "15"),
        )
    except ValueError:
        return 15


def _meta_ai_video_stabilize_gap_s() -> float:
    try:
        return max(
            0.2,
            float((os.environ.get("META_AI_VIDEO_PRE_SNAPSHOT_STABILIZE_GAP_S") or "0.5").strip() or "0.5"),
        )
    except ValueError:
        return 0.5


def _diff_pick_new_video_url(before_urls: list[str], after_urls: list[str]) -> str | None:
    """
    Escolhe o MP4 **deste** turno comparando listas **alinhadas por tile** (inclui ``""`` se o
    slot ainda não tinha src http no snapshot).

    Sem placeholders, ``before`` só tinha URLs já carregadas → o primeiro índice "novo" no array
    era muitas vezes um clip antigo a fazer lazy-load, não o vídeo recém-gerado.
    """
    if not after_urls:
        return None
    b_can = [_video_url_canonical(u) for u in before_urls]
    a_can = [_video_url_canonical(u) for u in after_urls]
    b_set = {c for c in b_can if c}

    def raw_http_at(i: int) -> str:
        if 0 <= i < len(after_urls):
            u = after_urls[i]
            if u and str(u).startswith("http"):
                return str(u)
        return ""

    def prefix_aligns_for_append() -> bool:
        if len(after_urls) <= len(before_urls):
            return False
        for i in range(len(before_urls)):
            bc, ac = b_can[i], a_can[i]
            if bc == ac:
                continue
            if not bc and not ac:
                continue
            return False
        return True

    def shift_aligns_prepend() -> bool:
        if len(after_urls) != len(before_urls) + 1 or not before_urls:
            return False
        for j in range(len(before_urls)):
            bc, ac = b_can[j], a_can[j + 1]
            if bc == ac:
                continue
            if not bc and not ac:
                continue
            return False
        return True

    # Append: mais tiles, prefixo igual (``""`` == ``""`` conta como igual).
    if len(after_urls) > len(before_urls) and prefix_aligns_for_append():
        u = raw_http_at(len(before_urls))
        if u:
            return u

    # Prepend: +1 tile, conteúdo anterior deslocado para a direita.
    if shift_aligns_prepend():
        u = raw_http_at(0)
        if u and a_can[0] not in b_set:
            return u

    # +N tiles ou prefixo instável (ex.: lazy-load a meio): primeiro slot novo com http.
    if len(after_urls) > len(before_urls):
        u = raw_http_at(len(before_urls))
        if u:
            return u

    if len(after_urls) < len(before_urls):
        for i in range(len(after_urls) - 1, -1, -1):
            if a_can[i] and a_can[i] not in b_set:
                u = raw_http_at(i)
                if u:
                    return u
        return None

    diff_idx = [i for i in range(len(after_urls)) if a_can[i] != b_can[i]]
    if len(diff_idx) == 1:
        u = raw_http_at(diff_idx[0])
        if u:
            return u
    if len(diff_idx) > 1:
        cand: list[tuple[int, str]] = []
        for i in diff_idx:
            u = raw_http_at(i)
            if u and a_can[i] not in b_set:
                cand.append((i, u))
        if len(cand) == 1:
            return cand[0][1]
        if len(cand) > 1:
            cand.sort(key=lambda t: t[0])
            # Vários URL novos no mesmo tick: lazy-load + clip novo — o pedido actual costuma ser o último tile.
            return cand[-1][1]
        u = raw_http_at(diff_idx[-1])
        if u:
            return u
    for i in range(len(after_urls) - 1, -1, -1):
        if a_can[i] and a_can[i] not in b_set:
            u = raw_http_at(i)
            if u:
                return u
    return None


def _pick_new_video_url_max_tile_index(before_list: list[str], after_list: list[str]) -> str | None:
    """
    Entre canónicos **novos** (não em ``before`` já resolvido), escolhe o do tile com **maior
    índice** no ``querySelectorAll`` (clip novo no fundo do feed). Na 2.ª geração, o vídeo
    anterior a fazer lazy-load no meio do feed não deve ganhar sobre o recém-gerado; o tie-break
    por “última resposta HTTP” favorecia o clip antigo a terminar de carregar depois.
    """
    b_set = {_video_url_canonical(u) for u in before_list if _video_url_canonical(u)}
    by_c: dict[str, tuple[int, str]] = {}
    for i, u in enumerate(after_list):
        if not u or not str(u).startswith("http"):
            continue
        c = _video_url_canonical(u)
        if not c or c in b_set:
            continue
        if c not in by_c or i > by_c[c][0]:
            by_c[c] = (i, str(u))
    if not by_c:
        return None
    _i, best_u = max(by_c.values(), key=lambda t: t[0])
    return best_u


def _chromium_launch_options(headless: bool) -> dict[str, Any]:
    """
    Chromium em Linux headless (Docker): sandbox e /dev/shm evitam falhas silenciosas;
    HOME em /tmp evita criar ``.pki/nssdb`` no bind mount ``./apps/api:/app``.
    """
    home_dir = "/tmp/tubequant-chromium-home"
    try:
        os.makedirs(home_dir, mode=0o700, exist_ok=True)
    except OSError:
        home_dir = os.environ.get("HOME", "/tmp")
    opts: dict[str, Any] = {
        "headless": headless,
        "env": {**os.environ, "HOME": home_dir},
    }
    if headless and sys.platform.startswith("linux"):
        opts["args"] = [
            "--disable-dev-shm-usage",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            # Reduz deteção de automação; sem isto o React da Meta pode ignorar o texto injectado só por DOM.
            "--disable-blink-features=AutomationControlled",
        ]
    return opts


# User-Agent estável (Linux + Chrome) para ``new_context``; alinha com headed Chromium real.
_META_PLAYWRIGHT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def _new_meta_context(browser, storage_state_path: str):
    """Contexto com viewport e UA realistas; ``storage_state`` traz a sessão Meta."""
    return await browser.new_context(
        storage_state=storage_state_path,
        viewport={"width": 1280, "height": 720},
        user_agent=_META_PLAYWRIGHT_UA,
        locale="en-US",
    )


async def _download_http_to_tempfile(url: str, timeout_s: float) -> str:
    """GET em streaming para disco (evita OOM em vídeos grandes)."""
    fd, path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    t = httpx.Timeout(timeout_s, connect=30.0)
    try:
        async with httpx.AsyncClient(timeout=t, follow_redirects=True) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                with open(path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=1024 * 1024):
                        f.write(chunk)
        return path
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


async def _fetch_meta_cdn_image_bytes(
    page,
    context,
    url: str,
    *,
    timeout_ms: int,
) -> tuple[bytes | None, str | None, str | None]:
    """
    Obtém bytes da imagem (fbcdn). ``APIRequestContext.get`` no worker pode falhar com IPv6
    (ex.: ENETUNREACH) enquanto o Chromium já carrega a mesma URL — por isso 1) fetch na página.
    """
    t_ms = max(5_000, min(int(timeout_ms), 300_000))
    try:
        pack = await page.evaluate(
            """async ([u, timeoutMs]) => {
              const ctrl = new AbortController();
              const tid = setTimeout(() => ctrl.abort(), timeoutMs);
              try {
                const r = await fetch(u, { signal: ctrl.signal, credentials: 'include' });
                clearTimeout(tid);
                const ct = (r.headers.get('content-type') || '').trim();
                if (!r.ok) return { ok: false, status: r.status, contentType: ct };
                const buf = await r.arrayBuffer();
                const bytes = Array.from(new Uint8Array(buf));
                return { ok: true, contentType: ct || 'image/jpeg', bytes };
              } catch (e) {
                clearTimeout(tid);
                return { ok: false, err: String(e) };
              }
            }""",
            [url, t_ms],
        )
        if isinstance(pack, dict) and pack.get("ok") and isinstance(pack.get("bytes"), list):
            raw = bytes(pack["bytes"])
            if len(raw) > 32:
                ct = (pack.get("contentType") or "image/jpeg").strip() or "image/jpeg"
                return raw, ct, None
        if isinstance(pack, dict) and pack.get("status"):
            logger.warning("Meta AI: fetch no browser devolveu HTTP %s", pack["status"])
        elif isinstance(pack, dict) and pack.get("err"):
            logger.warning("Meta AI: fetch no browser: %s", pack["err"][:300])
    except Exception as exc:
        logger.warning("Meta AI: evaluate fetch da imagem falhou: %s", exc)

    t = httpx.Timeout(t_ms / 1000.0, connect=30.0)
    try:
        async with httpx.AsyncClient(
            timeout=t,
            follow_redirects=True,
            headers={"User-Agent": _META_PLAYWRIGHT_UA},
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            ct = (resp.headers.get("content-type") or "image/jpeg").strip() or "image/jpeg"
            return resp.content, ct, None
    except Exception as exc:
        logger.warning("Meta AI: httpx GET da imagem falhou: %s", exc)

    try:
        resp = await context.request.get(url, timeout=timeout_ms)
        if not resp.ok:
            return None, None, f"http_{resp.status}"
        ct = (resp.headers.get("content-type") or "image/jpeg").strip() or "image/jpeg"
        return await resp.body(), ct, None
    except Exception as exc:
        return None, None, str(exc)[:500]


class MetaAiPlaywrightAdapter:
    """
    Abre Chromium com ``storage_state`` (login Meta pré-gravado).

    Referência de selectors: ``services/extensions/`` (apenas documentação; não em runtime).
    """

    __slots__ = (
        "_storage_state_path",
        "_sink",
        "_headless",
        "_base_url",
        "_image_single_suffix",
    )

    def __init__(
        self,
        storage_state_path: str,
        sink: MetaStorageSink,
        *,
        headless: bool = True,
        base_url: str = "https://www.meta.ai/create",
        image_single_suffix: str | None = None,
    ) -> None:
        self._storage_state_path = (storage_state_path or "").strip()
        self._sink = sink
        self._headless = headless
        self._base_url = (base_url or "https://www.meta.ai/create").strip()
        self._image_single_suffix = image_single_suffix

    def _effective_image_single_suffix(self) -> str:
        if self._image_single_suffix is not None:
            return (self._image_single_suffix or "").strip()
        try:
            from app.core.config import settings as app_settings

            return (getattr(app_settings, "meta_ai_image_single_suffix", "") or "").strip()
        except Exception:
            return ""

    def disponivel(self) -> bool:
        return bool(self._storage_state_path and os.path.isfile(self._storage_state_path))

    async def _composer_target(self, page, *, timeout_ms: int = 15_000):
        """
        Um único elemento do compositor. A Meta duplica ``data-testid="composer-input"``
        (textarea + Lexical ``contenteditable``) — selector largo viola strict mode.
        """
        ce = page.locator('[data-testid="composer-input"][contenteditable="true"]')
        ta = page.locator('textarea[data-testid="composer-input"]')
        try:
            await ce.first.wait_for(state="visible", timeout=timeout_ms)
            return ce.first
        except Exception:
            pass
        await ta.first.wait_for(state="visible", timeout=timeout_ms)
        return ta.first

    async def _wait_for_composer_visible(self, page, *, timeout_ms: int) -> ResultadoMetaAi | None:
        """Espera compositor visível; tenta reload uma vez (SPA após cookies)."""
        try:
            await self._composer_target(page, timeout_ms=timeout_ms)
            return None
        except Exception:
            u = ""
            try:
                u = page.url
            except Exception:
                pass
            logger.warning("Meta AI: compositor não visível (1ª tentativa) url=%s", u)
        try:
            await page.reload(wait_until="load", timeout=90_000)
            await self._composer_target(page, timeout_ms=timeout_ms)
            return None
        except Exception:
            pass
        cfg = (self._storage_state_path or "").replace("\\", "/")
        hint = (
            "O campo de criação não apareceu: sessão inválida/expirada, bloqueio da Meta em headless, ou UI alterada. "
            "Reexporte o storage_state após login na página de criar."
        )
        if "/apps/api/" in cfg and not cfg.startswith("/app/"):
            hint += (
                " Se o worker corre em Docker, no Admin use caminho vazio (default /app/meta_ai/…) "
                "ou um path dentro do contentor (ex.: /app/meta_ai/meta_ai_session.json), "
                "não o path absoluto do teu Linux no host."
            )
        return ResultadoMetaAi(
            ok=False,
            erro_codigo="meta_ai_login_required",
            metadados={"page_url": u, "hint": hint},
        )

    def _base_checks(
        self,
        prompt: str,
        user_id: str | None,
        reference_paths: list[str] | None,
        *,
        for_video: bool = False,
    ) -> ResultadoMetaAi | None:
        if not self.disponivel():
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_storage_state_not_found")
        if not (user_id or "").strip():
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_missing_user_context")
        if reference_paths and not for_video:
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_reference_not_supported")
        if for_video:
            if not (prompt or "").strip() and not reference_paths:
                return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_empty_prompt")
        elif not (prompt or "").strip():
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_empty_prompt")
        try:
            from playwright.async_api import async_playwright  # noqa: F401
        except ImportError:
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_playwright_import_error")
        return None

    async def gerar_imagem(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None = None,
        reference_paths: list[str] | None = None,
        timeout_s: float = 480.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        err = self._base_checks(prompt, user_id, reference_paths, for_video=False)
        if err:
            return err
        try:
            return await self._run_image_generation(
                prompt.strip(),
                aspect_ratio=aspect_ratio,
                timeout_s=_clamp_timeout_s(timeout_s, max_s=900.0),
                user_id=user_id.strip(),
                project_id=(project_id or "").strip() or None,
            )
        except Exception as exc:
            return _map_meta_ai_playwright_exception(exc, operation="gerar_imagem")

    async def gerar_video(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None = None,
        reference_paths: list[str] | None = None,
        timeout_s: float = 600.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        ref_list = [p.strip() for p in (reference_paths or []) if (p or "").strip()]
        err = self._base_checks(prompt, user_id, ref_list or None, for_video=True)
        if err:
            return err
        prompt_clean = (prompt or "").strip()
        if not prompt_clean:
            prompt_clean = (
                "Subtle natural motion, slow camera movement; keep composition and framing; "
                "cinematic look."
            )
        try:
            return await self._run_video_generation(
                prompt_clean,
                aspect_ratio=aspect_ratio,
                timeout_s=_clamp_timeout_s(timeout_s, max_s=1200.0),
                user_id=user_id.strip(),
                project_id=(project_id or "").strip() or None,
                reference_paths=ref_list or None,
            )
        except Exception as exc:
            return _map_meta_ai_playwright_exception(exc, operation="gerar_video")

    async def gerar_cena_imagem_e_video(
        self,
        prompt_imagem: str,
        *,
        prompt_video: str | None = None,
        aspect_ratio: str | None = None,
        timeout_imagem_s: float = 480.0,
        timeout_video_s: float = 600.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        err = self._base_checks(prompt_imagem, user_id, None, for_video=False)
        if err:
            return err
        video_clean = (prompt_video or "").strip()
        if not video_clean:
            video_clean = (
                "Subtle natural motion, slow camera movement; keep composition and framing; "
                "cinematic look."
            )
        try:
            ti = _clamp_timeout_s(timeout_imagem_s, max_s=900.0)
            tv = _clamp_timeout_s(timeout_video_s, max_s=1200.0)
            return await self._run_scene_bundle(
                prompt_imagem.strip(),
                video_clean,
                aspect_ratio=aspect_ratio,
                timeout_image_ms=max(5_000, int(ti * 1000)),
                timeout_video_ms=max(10_000, int(tv * 1000)),
                user_id=user_id.strip(),
                project_id=(project_id or "").strip() or None,
            )
        except Exception as exc:
            return _map_meta_ai_playwright_exception(exc, operation="gerar_cena_imagem_e_video")

    async def _run_image_generation(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None,
        timeout_s: float,
        user_id: str,
        project_id: str | None,
    ) -> ResultadoMetaAi:
        from playwright.async_api import async_playwright

        timeout_ms = max(5_000, int(timeout_s * 1000))

        async with async_playwright() as p:
            browser = await p.chromium.launch(**_chromium_launch_options(self._headless))
            try:
                context = await _new_meta_context(browser, self._storage_state_path)
                page = await context.new_page()
                await page.goto(self._base_url, wait_until="load", timeout=90_000)
                login_err = await self._wait_for_composer_visible(page, timeout_ms=75_000)
                if login_err:
                    return login_err

                await self._select_media_mode(page, "Image")
                await asyncio.sleep(0.35)
                label = _aspect_ratio_to_meta_label(aspect_ratio)
                if label:
                    await self._select_aspect_ratio(page, label)
                    await asyncio.sleep(_meta_ai_aspect_ratio_settle_s())

                await self._try_meta_ui_single_variation(page)

                prompt_for_meta = _compose_meta_image_user_prompt(
                    prompt,
                    aspect_ratio,
                    suffix=self._effective_image_single_suffix(),
                )

                filled = await self._fill_composer_meta(page, prompt_for_meta)
                if not filled:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_composer_not_filled",
                        metadados={"hint": "React não aceitou o texto; ver sessão e UI Meta."},
                    )
                await asyncio.sleep(0.4)
                before_snap = await page.evaluate(
                    """() => {
                      const genImgs = [...document.querySelectorAll('img[data-testid="generated-image"]')];
                      const genSrcs = genImgs.map((i) => i.getAttribute('src') || '');
                      const wide = [...document.querySelectorAll('img[src^="https://"]')].filter(
                        (i) => {
                          const r = i.getBoundingClientRect();
                          return r.width >= 100 && r.height >= 100;
                        }
                      );
                      const wideSrcs = wide.map((i) => i.getAttribute('src') || '');
                      return { genSrcs, wideSrcs };
                    }"""
                )
                await self._submit_composer(page)
                await asyncio.sleep(0.5)

                src = await self._wait_new_generated_image_src(page, timeout_ms, before_snap)
                if not src:
                    return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_timeout_or_ui_changed")

                data, ct, fetch_err = await _fetch_meta_cdn_image_bytes(
                    page, context, src, timeout_ms=timeout_ms
                )
                if not data:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_image_download_failed",
                        metadados={"detail": fetch_err or "empty body"},
                    )

                try:
                    image_id = await self._sink.save_image_bytes(
                        data,
                        user_id=user_id,
                        project_id=project_id,
                        content_type=ct,
                    )
                except Exception as save_exc:
                    logger.warning("Meta AI: sink falhou: %s", save_exc)
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_storage_save_failed",
                        metadados={"detail": str(save_exc)[:300]},
                    )

                return ResultadoMetaAi(
                    ok=True,
                    storage_id=image_id,
                    metadados={"content_type": ct, "source_url_prefix": src[:80]},
                )
            finally:
                await browser.close()

    async def _run_video_generation(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None,
        timeout_s: float,
        user_id: str,
        project_id: str | None,
        reference_paths: list[str] | None = None,
    ) -> ResultadoMetaAi:
        from playwright.async_api import async_playwright

        timeout_ms = max(10_000, int(timeout_s * 1000))
        tmp_path: str | None = None
        video_url: str | None = None
        ref_paths = [p for p in (reference_paths or []) if (p or "").strip()]
        if ref_paths:
            for p in ref_paths[:1]:
                if not os.path.isfile(p):
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_reference_file_missing",
                        metadados={"path": p[:200]},
                    )

        async with async_playwright() as p:
            browser = await p.chromium.launch(**_chromium_launch_options(self._headless))
            try:
                context = await _new_meta_context(browser, self._storage_state_path)
                page = await context.new_page()
                await page.goto(self._base_url, wait_until="load", timeout=90_000)
                login_err = await self._wait_for_composer_visible(page, timeout_ms=75_000)
                if login_err:
                    return login_err

                await self._select_media_mode(page, "Video")
                await asyncio.sleep(0.35)
                label = _aspect_ratio_to_meta_label(aspect_ratio)
                # Com imagem anexada, a proporção segue o frame; só texto livre usa o selector Meta.
                if label and not ref_paths:
                    await self._select_aspect_ratio(page, label)
                    await asyncio.sleep(_meta_ai_aspect_ratio_settle_s())

                if ref_paths:
                    ok_attach = await self._attach_reference_file_to_meta(page, ref_paths[0])
                    if not ok_attach:
                        return ResultadoMetaAi(
                            ok=False,
                            erro_codigo="meta_ai_reference_attach_failed",
                            metadados={
                                "hint": "Não foi possível anexar a imagem (input file / UI Meta).",
                            },
                        )

                filled = await self._fill_composer_meta(page, prompt)
                if not filled:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_composer_not_filled",
                        metadados={"hint": "React não aceitou o texto; ver sessão e UI Meta."},
                    )
                await asyncio.sleep(0.4)
                settle_pre = _meta_ai_video_pre_snapshot_settle_s()
                if settle_pre > 0:
                    await asyncio.sleep(settle_pre)
                _urls_before = await self._stabilize_meta_video_feed_snapshot(page)
                before_snap_v = {"videoSrcs": list(_urls_before)}
                network_mp4_candidates: list[tuple[float, str]] = []

                def _on_video_mp4_response(response) -> None:
                    try:
                        if response.status not in (200, 206):
                            return
                        u = response.url or ""
                        if ".mp4" not in u.lower():
                            return
                        host_ok = any(
                            h in u
                            for h in (
                                "fbcdn.net",
                                "facebook.com",
                                "fb.com",
                                "instagram.com",
                                "cdninstagram",
                            )
                        )
                        if not host_ok:
                            return
                        network_mp4_candidates.append((time.monotonic(), u))
                    except Exception:
                        pass

                page.on("response", _on_video_mp4_response)
                try:
                    submit_time = time.monotonic()
                    await self._submit_composer(page)
                    await asyncio.sleep(0.5)
                    try:
                        await page.evaluate(
                            "() => window.scrollTo(0, document.documentElement.scrollHeight)"
                        )
                    except Exception:
                        pass

                    video_url = await self._wait_new_generated_video_url(
                        page,
                        timeout_ms,
                        before_snap_v,
                        submit_time=submit_time,
                        network_candidates=network_mp4_candidates,
                    )
                finally:
                    try:
                        page.remove_listener("response", _on_video_mp4_response)
                    except Exception:
                        pass
            finally:
                await browser.close()

        if not video_url:
            return ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_video_timeout_or_ui_changed",
            )

        try:
            tmp_path = await _download_http_to_tempfile(video_url, timeout_s=timeout_s)
        except Exception as dl_exc:
            logger.warning("Meta AI: download vídeo falhou: %s", dl_exc)
            return ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_video_download_failed",
                metadados={"detail": str(dl_exc)[:300]},
            )

        try:
            try:
                video_id = await self._sink.save_video_path(
                    tmp_path,
                    user_id=user_id,
                    project_id=project_id,
                )
            except Exception as save_exc:
                logger.warning("Meta AI: sink vídeo falhou: %s", save_exc)
                return ResultadoMetaAi(
                    ok=False,
                    erro_codigo="meta_ai_storage_save_failed",
                    metadados={"detail": str(save_exc)[:300]},
                )
            return ResultadoMetaAi(
                ok=True,
                storage_id=video_id,
                metadados={"source_url_prefix": video_url[:80]},
            )
        finally:
            if tmp_path and os.path.isfile(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    async def _run_scene_bundle(
        self,
        image_prompt: str,
        video_prompt: str,
        *,
        aspect_ratio: str | None,
        timeout_image_ms: int,
        timeout_video_ms: int,
        user_id: str,
        project_id: str | None,
    ) -> ResultadoMetaAi:
        """Mesma página: imagem → ficheiro temporário → modo vídeo com anexo → clip."""
        from playwright.async_api import async_playwright

        tmp_image_path: str | None = None
        video_url: str | None = None
        video_tmp_path: str | None = None
        ct: str = "image/jpeg"
        image_id: str | None = None

        async with async_playwright() as p:
            browser = await p.chromium.launch(**_chromium_launch_options(self._headless))
            try:
                context = await _new_meta_context(browser, self._storage_state_path)
                page = await context.new_page()
                await page.goto(self._base_url, wait_until="load", timeout=90_000)
                login_err = await self._wait_for_composer_visible(page, timeout_ms=75_000)
                if login_err:
                    return login_err

                await self._select_media_mode(page, "Image")
                await asyncio.sleep(0.35)
                label = _aspect_ratio_to_meta_label(aspect_ratio)
                if label:
                    await self._select_aspect_ratio(page, label)
                    await asyncio.sleep(_meta_ai_aspect_ratio_settle_s())

                await self._try_meta_ui_single_variation(page)

                prompt_for_meta = _compose_meta_image_user_prompt(
                    image_prompt,
                    aspect_ratio,
                    suffix=self._effective_image_single_suffix(),
                )

                filled = await self._fill_composer_meta(page, prompt_for_meta)
                if not filled:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_composer_not_filled",
                        metadados={"hint": "React não aceitou o texto; ver sessão e UI Meta."},
                    )
                await asyncio.sleep(0.4)
                before_snap = await page.evaluate(
                    """() => {
                      const genImgs = [...document.querySelectorAll('img[data-testid="generated-image"]')];
                      const genSrcs = genImgs.map((i) => i.getAttribute('src') || '');
                      const wide = [...document.querySelectorAll('img[src^="https://"]')].filter(
                        (i) => {
                          const r = i.getBoundingClientRect();
                          return r.width >= 100 && r.height >= 100;
                        }
                      );
                      const wideSrcs = wide.map((i) => i.getAttribute('src') || '');
                      return { genSrcs, wideSrcs };
                    }"""
                )
                await self._submit_composer(page)
                await asyncio.sleep(0.5)

                src = await self._wait_new_generated_image_src(page, timeout_image_ms, before_snap)
                if not src:
                    return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_timeout_or_ui_changed")

                data, ct, fetch_err = await _fetch_meta_cdn_image_bytes(
                    page, context, src, timeout_ms=timeout_image_ms
                )
                if not data:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_image_download_failed",
                        metadados={"detail": fetch_err or "empty body"},
                    )

                try:
                    image_id = await self._sink.save_image_bytes(
                        data,
                        user_id=user_id,
                        project_id=project_id,
                        content_type=ct,
                    )
                except Exception as save_exc:
                    logger.warning("Meta AI: sink imagem (cena): %s", save_exc)
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_storage_save_failed",
                        metadados={"detail": str(save_exc)[:300]},
                    )

                ext = ".png" if "png" in (ct or "").lower() else ".jpg"
                fd, tmp_image_path = tempfile.mkstemp(suffix=ext)
                try:
                    os.write(fd, data)
                finally:
                    os.close(fd)

                await self._select_media_mode(page, "Video")
                await asyncio.sleep(0.35)

                ok_attach = await self._attach_reference_file_to_meta(page, tmp_image_path)
                if not ok_attach:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_reference_attach_failed",
                        metadados={
                            "hint": "Não foi possível anexar a imagem (input file / UI Meta).",
                        },
                    )

                filled_v = await self._fill_composer_meta(page, video_prompt)
                if not filled_v:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_composer_not_filled",
                        metadados={"hint": "React não aceitou o prompt de vídeo; ver sessão e UI Meta."},
                    )
                await asyncio.sleep(0.4)
                settle_pre = _meta_ai_video_pre_snapshot_settle_s()
                if settle_pre > 0:
                    await asyncio.sleep(settle_pre)
                _urls_before = await self._stabilize_meta_video_feed_snapshot(page)
                before_snap_v = {"videoSrcs": list(_urls_before)}
                network_mp4_candidates: list[tuple[float, str]] = []

                def _on_video_mp4_response(response) -> None:
                    try:
                        if response.status not in (200, 206):
                            return
                        u = response.url or ""
                        if ".mp4" not in u.lower():
                            return
                        host_ok = any(
                            h in u
                            for h in (
                                "fbcdn.net",
                                "facebook.com",
                                "fb.com",
                                "instagram.com",
                                "cdninstagram",
                            )
                        )
                        if not host_ok:
                            return
                        network_mp4_candidates.append((time.monotonic(), u))
                    except Exception:
                        pass

                page.on("response", _on_video_mp4_response)
                try:
                    submit_time = time.monotonic()
                    await self._submit_composer(page)
                    await asyncio.sleep(0.5)
                    try:
                        await page.evaluate(
                            "() => window.scrollTo(0, document.documentElement.scrollHeight)"
                        )
                    except Exception:
                        pass

                    video_url = await self._wait_new_generated_video_url(
                        page,
                        timeout_video_ms,
                        before_snap_v,
                        submit_time=submit_time,
                        network_candidates=network_mp4_candidates,
                    )
                finally:
                    try:
                        page.remove_listener("response", _on_video_mp4_response)
                    except Exception:
                        pass
            finally:
                await browser.close()

        if tmp_image_path and os.path.isfile(tmp_image_path):
            try:
                os.unlink(tmp_image_path)
            except OSError:
                pass

        if not video_url:
            return ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_video_timeout_or_ui_changed",
            )

        try:
            video_tmp_path = await _download_http_to_tempfile(
                video_url, timeout_s=max(30.0, timeout_video_ms / 1000.0)
            )
        except Exception as dl_exc:
            logger.warning("Meta AI: download vídeo (cena) falhou: %s", dl_exc)
            return ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_video_download_failed",
                metadados={"detail": str(dl_exc)[:300]},
            )

        try:
            try:
                video_id = await self._sink.save_video_path(
                    video_tmp_path,
                    user_id=user_id,
                    project_id=project_id,
                )
            except Exception as save_exc:
                logger.warning("Meta AI: sink vídeo (cena) falhou: %s", save_exc)
                return ResultadoMetaAi(
                    ok=False,
                    erro_codigo="meta_ai_storage_save_failed",
                    metadados={"detail": str(save_exc)[:300]},
                )
            return ResultadoMetaAi(
                ok=True,
                storage_id=image_id,
                metadados={
                    "content_type": ct,
                    "scene_video_storage_id": video_id,
                    "source_url_prefix": (video_url or "")[:80],
                },
            )
        finally:
            if video_tmp_path and os.path.isfile(video_tmp_path):
                try:
                    os.unlink(video_tmp_path)
                except OSError:
                    pass

    async def _select_media_mode(self, page, mode: MediaMode) -> None:
        triggers = page.locator('button[data-slot="select-trigger"]')
        n = await triggers.count()
        if n < 1:
            return
        first = triggers.nth(0)
        try:
            txt = (await first.inner_text()).strip()
        except Exception:
            return
        if mode in txt:
            return
        if "Video" not in txt and "Image" not in txt:
            return
        await first.click()
        await asyncio.sleep(0.35)
        opt = page.locator('[role="option"]').filter(has_text=mode)
        if await opt.count() > 0:
            await opt.first.click()
        await asyncio.sleep(0.25)

    async def _try_meta_ui_single_variation(self, page) -> None:
        """
        A Meta costuma gerar 4 miniaturas por pedido. Se existir controlo de UI (ex.: rádio «1»),
        selecciona-o; caso contrário não falha. O sufixo de prompt em ``meta_ai_image_single_suffix``
        reforça o pedido de uma só imagem quando a UI não expõe opção (``meta_ai_image_single_suffix``).
        """
        if (os.environ.get("META_AI_TRY_UI_SINGLE_IMAGE") or "1").strip().lower() in (
            "0",
            "false",
            "no",
        ):
            return
        try:
            for pattern in (r"^1$", r"^one$", r"single"):
                loc = page.get_by_role("radio", name=re.compile(pattern, re.I))
                if await loc.count() > 0:
                    await loc.first.click()
                    await asyncio.sleep(0.25)
                    return
        except Exception:
            return

    async def _select_aspect_ratio(self, page, label: str) -> None:
        """
        A ordem dos ``select-trigger`` na meta.ai/create muda: antes o 2.º era quase sempre a
        proporção; agora pode vir antes do modo ou depois de mais selects. Percorremos vários
        índices e fechamos com Escape se o menu não for o da proporção.
        """
        patterns = _aspect_ratio_option_patterns(label)
        triggers = page.locator('button[data-slot="select-trigger"]')
        n = await triggers.count()
        if n < 1:
            return
        if n == 1:
            order = [0]
        else:
            # 1º tenta índices 1..n-1 (regra antiga Meta); 0 só se não for só o interruptor Imagem/Vídeo.
            order = list(range(1, n))
            try:
                first_txt = (await triggers.nth(0).inner_text()).strip()
            except Exception:
                first_txt = ""
            if not _meta_trigger_text_looks_like_media_mode_only(first_txt):
                order.append(0)

        async def _try_pick_at(idx: int) -> bool:
            trig = triggers.nth(idx)
            try:
                if not await trig.is_visible():
                    return False
            except Exception:
                return False
            try:
                await trig.click(timeout=10_000)
            except Exception:
                return False
            await asyncio.sleep(0.35)
            for pat in patterns:
                opt = page.locator('[role="option"]').filter(has_text=pat)
                if await opt.count() > 0:
                    await opt.first.click()
                    await asyncio.sleep(0.35)
                    return True
            try:
                await page.keyboard.press("Escape")
            except Exception:
                pass
            await asyncio.sleep(0.2)
            return False

        for idx in order:
            if await _try_pick_at(idx):
                return
        logger.warning(
            "Meta AI: não foi possível seleccionar a proporção %s após tentar %s select-trigger(s); "
            "a UI pode ter mudado (ver _select_aspect_ratio).",
            label,
            n,
        )

    async def _attach_reference_file_to_meta(self, page, path: str) -> bool:
        """
        Anexa uma imagem local ao compositor (modo vídeo) para animar o frame já gerado.
        Alinha com §6.4 do doc: ``input[type="file"]`` (muitas vezes hidden).
        """
        if not path or not os.path.isfile(path):
            return False
        selectors = (
            'input[type="file"][accept*="image"]',
            'input[type="file"][accept*="image/*"]',
            'input[type="file"][multiple]',
            'input[type="file"]',
        )
        for sel in selectors:
            loc = page.locator(sel)
            if await loc.count() < 1:
                continue
            try:
                await loc.first.set_input_files(path)
                await asyncio.sleep(1.2)
                return True
            except Exception as exc:
                logger.warning("Meta AI: set_input_files (%s) falhou: %s", sel, exc)
        try:
            for pat in (
                re.compile(r"upload", re.I),
                re.compile(r"attach", re.I),
                re.compile(r"add\s+(image|photo)", re.I),
                re.compile(r"carregar", re.I),
            ):
                btn = page.get_by_role("button", name=pat)
                if await btn.count() > 0:
                    await btn.first.click()
                    await asyncio.sleep(0.45)
                    loc = page.locator('input[type="file"]')
                    if await loc.count() > 0:
                        await loc.first.set_input_files(path)
                        await asyncio.sleep(1.2)
                        return True
        except Exception as exc:
            logger.warning("Meta AI: fluxo alternativo de upload falhou: %s", exc)
        return False

    async def _fill_composer_meta(self, page, text: str) -> bool:
        """
        A Meta usa React controlado: ``evaluate`` + um só ``input`` muitas vezes **não** actualiza o estado,
        o botão Enviar fica inactivo ou o pedido não corre. Playwright ``fill`` dispara a cadeia de eventos certa.
        """
        loc = await self._composer_target(page, timeout_ms=15_000)
        await loc.click()
        try:
            await loc.fill("")
            await loc.fill(text)
        except Exception:
            await self._fill_composer_react_dom_fallback(page, text)
        await asyncio.sleep(0.15)
        got = await self._composer_text_snapshot(loc)
        if len(got) < max(1, len(text.strip()) // 2):
            logger.warning(
                "Meta AI: compositor parece vazio após fill (esperado ~%s chars, obtido %s)",
                len(text.strip()),
                len(got),
            )
            await self._fill_composer_react_dom_fallback(page, text)
            await asyncio.sleep(0.15)
            got = await self._composer_text_snapshot(loc)
        return len(got) > 0

    async def _composer_text_snapshot(self, loc) -> str:
        """``textarea`` usa ``input_value``; ``contenteditable`` usa ``inner_text``."""
        try:
            return (await loc.input_value()).strip()
        except Exception:
            try:
                return (await loc.inner_text()).strip()
            except Exception:
                return ""

    async def _fill_composer_react_dom_fallback(self, page, text: str) -> None:
        """Último recurso: manipulação directa + eventos que alguns hosts React aceitam."""
        await page.evaluate(
            """([t]) => {
                const el = document.querySelector('[data-testid="composer-input"][contenteditable="true"]')
                    || document.querySelector('textarea[data-testid="composer-input"]');
                if (!el) return;
                if (el.isContentEditable) {
                    el.focus();
                    el.innerText = t;
                    el.dispatchEvent(new InputEvent('input', { bubbles: true, data: t }));
                    return;
                }
                const proto = Object.getOwnPropertyDescriptor(
                    window.HTMLTextAreaElement.prototype, 'value');
                if (proto && proto.set) proto.set.call(el, t);
                else el.value = t;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            [text],
        )

    async def _submit_composer(self, page) -> None:
        comp = await self._composer_target(page, timeout_ms=10_000)
        btn = page.locator('[data-testid="composer-send-button"]')
        if await btn.count() > 0:
            try:
                await btn.first.wait_for(state="visible", timeout=5_000)
                if await btn.first.is_enabled():
                    await btn.first.click()
                    return
            except Exception:
                pass
        # Um único envio: Control+Enter + Enter em sequência disparava dois pedidos na Meta (várias imagens).
        await comp.press("Enter")

    async def _wait_new_generated_image_src(
        self, page, timeout_ms: int, before_snap: dict[str, Any]
    ) -> str | None:
        """
        Espera o lote de imagens novo (a Meta devolve várias variações por pedido).

        Antes devolvíamos a **primeira** miniatura nova no DOM — com4 opções isso raramente
        coincidia com a que o utilizador vê no Kit / com o frame que o vídeo deve animar.
        Aguarda ``META_AI_IMAGE_BATCH_SETTLE_S`` (default ~0,9s), re-lê a lista e escolhe
        ``first`` ou ``last`` (default ``last``, variável ``META_AI_IMAGE_BATCH_PICK``).
        """
        before_gen = list(before_snap.get("genSrcs") or [])
        before_wide = list(before_snap.get("wideSrcs") or [])
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        pick_mode = _meta_ai_image_batch_pick_mode()
        settle_s = _meta_ai_image_batch_settle_s()

        def _pick_from_list(urls: list[str]) -> str | None:
            if not urls:
                return None
            if pick_mode == "first":
                return str(urls[0])
            return str(urls[-1])

        while time.monotonic() < deadline:
            lists1 = await page.evaluate(
                _META_AI_COLLECT_NEW_IMAGE_BATCH_JS,
                [before_gen, before_wide],
            )
            gen1 = [str(s) for s in (lists1.get("gen") or []) if s]
            if gen1:
                await asyncio.sleep(settle_s)
                lists2 = await page.evaluate(
                    _META_AI_COLLECT_NEW_IMAGE_BATCH_JS,
                    [before_gen, before_wide],
                )
                gen2 = [str(s) for s in (lists2.get("gen") or []) if s]
                final_gen = gen2 if len(gen2) >= len(gen1) else gen1
                picked = _pick_from_list(final_gen)
                if picked:
                    return picked

            wide1 = [str(s) for s in (lists1.get("wide") or []) if s]
            if wide1:
                await asyncio.sleep(settle_s)
                lists2w = await page.evaluate(
                    _META_AI_COLLECT_NEW_IMAGE_BATCH_JS,
                    [before_gen, before_wide],
                )
                wide2 = [str(s) for s in (lists2w.get("wide") or []) if s]
                final_wide = wide2 if len(wide2) >= len(wide1) else wide1
                picked_w = _pick_from_list(final_wide)
                if picked_w:
                    return picked_w

            await asyncio.sleep(0.45)
        snap = await page.evaluate(
            """() => {
              const gen = document.querySelectorAll('img[data-testid="generated-image"]').length;
              const wide = [...document.querySelectorAll('img[src^="https://"]')].filter(
                (i) => {
                  const r = i.getBoundingClientRect();
                  return r.width >= 100 && r.height >= 100;
                }
              ).length;
              return { gen, wide };
            }"""
        )
        logger.warning(
            "Meta AI: timeout à espera de imagem nova por src (antes %s thumbs conhecidas; agora gen=%s wide=%s)",
            len(before_gen),
            snap.get("gen"),
            snap.get("wide"),
        )
        return None

    async def _stabilize_meta_video_feed_snapshot(self, page) -> list[str]:
        """Duas leituras consecutivas iguais após scroll — inclui vídeos antigos no ``before``."""
        rounds = _meta_ai_video_stabilize_rounds()
        gap = _meta_ai_video_stabilize_gap_s()
        prev: list[str] | None = None
        cur: list[str] = []
        for _ in range(rounds):
            try:
                await page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
            except Exception:
                pass
            await asyncio.sleep(gap)
            raw = await page.evaluate(_META_AI_COLLECT_VIDEO_SRCS_JS)
            cur = [str(u) for u in (raw or [])]
            if prev is not None and cur == prev:
                return cur
            prev = list(cur)
        logger.warning(
            "Meta AI: feed de vídeo não estabilizou em %s rondas (%s tiles); usa última leitura",
            rounds,
            len(cur),
        )
        return cur

    def _pick_video_after_submit(self, before_list: list[str], after_list: list[str]) -> str | None:
        u = _pick_new_video_url_max_tile_index(before_list, after_list)
        if u:
            return u
        return _diff_pick_new_video_url(before_list, after_list)

    async def _wait_new_generated_video_url(
        self,
        page,
        timeout_ms: int,
        before_snap: dict[str, Any],
        *,
        submit_time: float,
        network_candidates: list[tuple[float, str]],
    ) -> str | None:
        """
        Espera o vídeo **deste** pedido.

        - Escolha principal: canónico novo no tile de **maior índice** (clip novo no fundo).
        - Fallback: ``_diff_pick_new_video_url`` (prepend / edge cases).
        - **Debounce:** confirma canónico estável após pausa.
        - **Rede:** só após ``META_AI_VIDEO_MIN_NETWORK_S`` sem decisão por DOM.
        """
        before_list = list(before_snap.get("videoSrcs") or [])
        before_canon = {_video_url_canonical(u) for u in before_list if _video_url_canonical(u)}
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        poll_s = 0.45
        t_submit = float(submit_time)
        loop_started = time.monotonic()
        try:
            min_s_before_network = max(
                25.0,
                float((os.environ.get("META_AI_VIDEO_MIN_NETWORK_S") or "55").strip() or "55"),
            )
        except ValueError:
            min_s_before_network = 55.0
        try:
            debounce_s = max(
                0.0,
                float((os.environ.get("META_AI_VIDEO_DEBOUNCE_S") or "1.15").strip() or "1.15"),
            )
        except ValueError:
            debounce_s = 1.15

        while time.monotonic() < deadline:
            try:
                await page.evaluate(
                    "() => window.scrollTo(0, document.documentElement.scrollHeight)"
                )
            except Exception:
                pass

            after_raw = await page.evaluate(_META_AI_COLLECT_VIDEO_SRCS_JS)
            after_list = [str(u) for u in (after_raw or [])]
            dom_url = self._pick_video_after_submit(before_list, after_list)
            if dom_url:
                if debounce_s > 0:
                    await asyncio.sleep(debounce_s)
                    try:
                        await page.evaluate(
                            "() => window.scrollTo(0, document.documentElement.scrollHeight)"
                        )
                    except Exception:
                        pass
                    after2_raw = await page.evaluate(_META_AI_COLLECT_VIDEO_SRCS_JS)
                    after2 = [str(u) for u in (after2_raw or [])]
                    dom2 = self._pick_video_after_submit(before_list, after2)
                    c0 = _video_url_canonical(dom_url)
                    c1 = _video_url_canonical(dom2) if dom2 else ""
                    if c1 and c1 == c0:
                        return str(dom2)
                    if dom2 and c1 and c1 != c0:
                        await asyncio.sleep(min(1.0, debounce_s * 0.85))
                        try:
                            await page.evaluate(
                                "() => window.scrollTo(0, document.documentElement.scrollHeight)"
                            )
                        except Exception:
                            pass
                        after3_raw = await page.evaluate(_META_AI_COLLECT_VIDEO_SRCS_JS)
                        after3 = [str(u) for u in (after3_raw or [])]
                        dom3 = self._pick_video_after_submit(before_list, after3)
                        c2 = _video_url_canonical(dom3) if dom3 else ""
                        if c2 == c1 and dom3:
                            return str(dom3)
                        return str(dom2)
                    await asyncio.sleep(poll_s)
                    continue
                return str(dom_url)

            if (time.monotonic() - loop_started) >= min_s_before_network:
                allowed_dom_canon = {
                    _video_url_canonical(u)
                    for u in after_list
                    if u and str(u).startswith("http") and _video_url_canonical(u) not in before_canon
                }
                net_url: str | None = None
                best_t = -1.0
                for t_mono, u in network_candidates:
                    if t_mono < t_submit - 0.05:
                        continue
                    c = _video_url_canonical(u)
                    if not c or c in before_canon:
                        continue
                    if allowed_dom_canon and c not in allowed_dom_canon:
                        continue
                    if t_mono > best_t:
                        net_url = u
                        best_t = t_mono
                if net_url:
                    return net_url

            await asyncio.sleep(poll_s)
        snap = await page.evaluate(
            """() => {
              let withHttp = 0;
              for (const tile of document.querySelectorAll(
                'div[data-testid="generated-video"]'
              )) {
                let u = tile.getAttribute('data-video-url') || '';
                if (!u.startsWith('http')) {
                  const vid = tile.querySelector('video');
                  if (vid) u = vid.getAttribute('src') || '';
                }
                if (u.startsWith('http')) withHttp += 1;
              }
              return {
                tiles: document.querySelectorAll('div[data-testid="generated-video"]').length,
                withHttp,
              };
            }"""
        )
        logger.warning(
            "Meta AI: timeout à espera de vídeo novo (canónico; antes %s paths; tiles=%s com_http=%s; "
            "candidatos_rede=%s)",
            len(before_canon),
            snap.get("tiles"),
            snap.get("withHttp"),
            len(network_candidates),
        )
        return None
