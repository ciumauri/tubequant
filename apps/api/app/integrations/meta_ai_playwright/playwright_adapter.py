"""Geração de imagem no meta.ai via Playwright (UI). Vídeo: ainda não suportado."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from app.integrations.meta_ai_playwright.port import MetaStorageSink
from app.integrations.meta_ai_playwright.types import ResultadoMetaAi

logger = logging.getLogger(__name__)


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
    )

    def __init__(
        self,
        storage_state_path: str,
        sink: MetaStorageSink,
        *,
        headless: bool = True,
        base_url: str = "https://www.meta.ai/create",
    ) -> None:
        self._storage_state_path = (storage_state_path or "").strip()
        self._sink = sink
        self._headless = headless
        self._base_url = (base_url or "https://www.meta.ai/create").strip()

    def disponivel(self) -> bool:
        return bool(self._storage_state_path and os.path.isfile(self._storage_state_path))

    async def gerar_imagem(
        self,
        prompt: str,
        *,
        aspect_ratio: str | None = None,
        reference_paths: list[str] | None = None,
        timeout_s: float = 300.0,
        user_id: str | None = None,
        project_id: str | None = None,
    ) -> ResultadoMetaAi:
        if not self.disponivel():
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_storage_state_not_found")
        if not (user_id or "").strip():
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_missing_user_context")
        if reference_paths:
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_reference_not_supported")

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_playwright_import_error")

        ptext = (prompt or "").strip()
        if not ptext:
            return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_empty_prompt")

        try:
            return await self._run_image_generation(
                ptext,
                aspect_ratio=aspect_ratio,
                timeout_s=timeout_s,
                user_id=user_id.strip(),
                project_id=(project_id or "").strip() or None,
            )
        except Exception as exc:
            logger.exception("Meta AI Playwright: falha em gerar_imagem")
            return ResultadoMetaAi(
                ok=False,
                erro_codigo="meta_ai_playwright_error",
                metadados={"detail": str(exc)[:500]},
            )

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
        return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_video_not_implemented")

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

        timeout_ms = max(5_000, int(min(timeout_s, 900.0) * 1000))

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self._headless)
            try:
                context = await browser.new_context(storage_state=self._storage_state_path)
                page = await context.new_page()
                await page.goto(self._base_url, wait_until="domcontentloaded", timeout=60_000)

                ta = page.locator('[data-testid="composer-input"]')
                try:
                    await ta.wait_for(state="visible", timeout=30_000)
                except Exception:
                    return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_login_required")

                await self._select_image_mode(page)
                await asyncio.sleep(0.35)
                label = _aspect_ratio_to_meta_label(aspect_ratio)
                if label:
                    await self._select_aspect_ratio(page, label)
                    await asyncio.sleep(0.35)

                await self._fill_composer_react(page, prompt)
                await asyncio.sleep(0.4)
                before_imgs = await page.evaluate(
                    "() => document.querySelectorAll('img[data-testid=\"generated-image\"]').length"
                )
                await self._submit_composer(page)
                await asyncio.sleep(0.5)

                src = await self._wait_new_generated_image_src(
                    page, timeout_ms, int(before_imgs or 0)
                )
                if not src:
                    return ResultadoMetaAi(ok=False, erro_codigo="meta_ai_timeout_or_ui_changed")

                resp = await context.request.get(src, timeout=timeout_ms)
                if not resp.ok:
                    return ResultadoMetaAi(
                        ok=False,
                        erro_codigo="meta_ai_image_download_failed",
                        metadados={"http": resp.status},
                    )
                data = await resp.body()
                ct = resp.headers.get("content-type") or "image/jpeg"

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

    async def _select_image_mode(self, page) -> None:
        triggers = page.locator('button[data-slot="select-trigger"]')
        n = await triggers.count()
        if n < 1:
            return
        first = triggers.nth(0)
        try:
            txt = (await first.inner_text()).strip()
        except Exception:
            return
        if "Image" in txt:
            return
        if "Video" not in txt and "Image" not in txt:
            return
        await first.click()
        await asyncio.sleep(0.35)
        opt = page.locator('[role="option"]').filter(has_text="Image")
        if await opt.count() > 0:
            await opt.first.click()
        await asyncio.sleep(0.25)

    async def _select_aspect_ratio(self, page, label: str) -> None:
        triggers = page.locator('button[data-slot="select-trigger"]')
        n = await triggers.count()
        if n < 2:
            return
        second = triggers.nth(1)
        await second.click()
        await asyncio.sleep(0.35)
        opt = page.locator('[role="option"]').filter(has_text=label)
        if await opt.count() > 0:
            await opt.first.click()
        await asyncio.sleep(0.25)

    async def _fill_composer_react(self, page, text: str) -> None:
        await page.evaluate(
            """([t]) => {
                const el = document.querySelector('[data-testid="composer-input"]');
                if (!el) return;
                const proto = Object.getOwnPropertyDescriptor(
                    window.HTMLTextAreaElement.prototype, 'value');
                if (proto && proto.set) proto.set.call(el, t);
                else el.value = t;
                el.dispatchEvent(new Event('input', { bubbles: true }));
            }""",
            [text],
        )

    async def _submit_composer(self, page) -> None:
        btn = page.locator('[data-testid="composer-send-button"]')
        if await btn.count() > 0:
            try:
                if await btn.first.is_enabled():
                    await btn.first.click()
                    return
            except Exception:
                pass
        await page.locator('[data-testid="composer-input"]').press("Enter")

    async def _wait_new_generated_image_src(
        self, page, timeout_ms: int, before_count: int
    ) -> str | None:
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        while time.monotonic() < deadline:
            src = await page.evaluate(
                """([b]) => {
                  const imgs = document.querySelectorAll('img[data-testid="generated-image"]');
                  if (imgs.length <= b) return null;
                  const last = imgs[imgs.length - 1];
                  const s = last.getAttribute('src') || '';
                  return (s.startsWith('http') && s.length > 12) ? s : null;
                }""",
                [before_count],
            )
            if src:
                return str(src)
            await asyncio.sleep(0.45)
        return None
