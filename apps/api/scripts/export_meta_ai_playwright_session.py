#!/usr/bin/env python3
"""
Abre o Chromium do Playwright (com janela), carrega meta.ai/create e grava storage_state em JSON.

IMPORTANTE: fazer login no Chrome ou Firefox “normal” NÃO cria este ficheiro — são perfis
separados. Tem de fazer login na janela que ESTE script abre (Chromium do Playwright) e,
no terminal, prima ENTER para exportar.

Uso (na máquina onde consegue fazer login na Meta):
  cd apps/api && python scripts/export_meta_ai_playwright_session.py
  # Por defeito grava em apps/api/meta_ai/meta_ai_storage_state.json

Requisitos: pip install playwright && playwright install chromium

Depois: envie o JSON em Admin → Vídeo → Meta AI, ou copie para o servidor e defina o caminho.
Não commite o JSON (contém cookies).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Literal

LaunchMode = Literal["auto", "bundled", "chrome", "msedge"]

# apps/api/scripts/thisfile → apps/api
_API_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STORAGE_STATE_PATH = _API_ROOT / "meta_ai" / "meta_ai_storage_state.json"


async def _wait_for_enter_to_save() -> None:
    """
    Espera ENTER no terminal real. IDEs (Run / debug) muitas vezes não ligam stdin ao teclado —
    nesse caso tentamos ``/dev/tty`` no Linux/macOS.
    """

    def _blocking_wait() -> None:
        msg = "\n>>> Prima ENTER aqui para GRAVAR o JSON (sem isto o ficheiro não é criado).\n"
        sys.stdout.write(msg)
        sys.stdout.flush()
        if sys.stdin.isatty():
            try:
                input()
            except EOFError:
                pass
            else:
                return
        if sys.platform == "win32":
            print(
                "ERRO: stdin não aceita ENTER (ex.: a correr pelo botão Run do IDE).\n"
                "Abra o PowerShell ou CMD, faça cd à pasta apps/api e execute:\n"
                "  python scripts\\export_meta_ai_playwright_session.py\n",
                file=sys.stderr,
                flush=True,
            )
            raise SystemExit(3)
        try:
            with open("/dev/tty", "r", encoding="utf-8", errors="replace") as tty:
                sys.stdout.write(msg)
                sys.stdout.flush()
                tty.readline()
        except OSError:
            print(
                "ERRO: não há terminal interativo (stdin nem /dev/tty).\n"
                "Não use o botão «Run» do editor. Abra um terminal normal (bash), cd apps/api:\n"
                "  python3 scripts/export_meta_ai_playwright_session.py\n",
                file=sys.stderr,
                flush=True,
            )
            raise SystemExit(3)

    await asyncio.to_thread(_blocking_wait)


def _warn_if_no_gui() -> None:
    if sys.platform.startswith("win"):
        return
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return
    print(
        "AVISO: sem DISPLAY nem WAYLAND_DISPLAY — não há ambiente gráfico. "
        "Em servidor SSH ou WSL sem GUI, a janela não abre. Use máquina com ambiente de trabalho ou X forwarding.\n",
        file=sys.stderr,
        flush=True,
    )


async def _launch_visible_browser(p, mode: LaunchMode) -> object:
    """``auto``: empacotado e, se falhar, Chrome do sistema. ``bundled``: só empacotado."""
    if mode == "bundled":
        return await p.chromium.launch(headless=False)
    if mode == "chrome":
        return await p.chromium.launch(headless=False, channel="chrome")
    if mode == "msedge":
        return await p.chromium.launch(headless=False, channel="msedge")
    try:
        return await p.chromium.launch(headless=False)
    except Exception as exc:
        print(
            f"Não foi possível abrir o Chromium do Playwright ({exc!s}).\n"
            "A tentar o Google Chrome instalado no sistema (ex.: apt install google-chrome-stable)…\n",
            file=sys.stderr,
            flush=True,
        )
        try:
            return await p.chromium.launch(headless=False, channel="chrome")
        except Exception as exc2:
            print(
                "Também falhou abrir o Chrome do sistema.\n"
                "Corra: python3 -m playwright install chromium\n"
                "Em Linux pode faltar: sudo python3 -m playwright install-deps chromium\n",
                file=sys.stderr,
                flush=True,
            )
            raise SystemExit(2) from exc2


async def _run(out: Path, start_url: str, *, launch_mode: LaunchMode) -> None:
    try:
        from playwright.async_api import async_playwright
    except ImportError as e:
        print("Instale Playwright: pip install playwright && playwright install chromium", file=sys.stderr)
        raise SystemExit(1) from e

    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    _warn_if_no_gui()

    print(
        "\n"
        "Fluxo: 1) janela do browser abre 2) login na Meta nessa janela\n"
        " 3) volte ao terminal e prima ENTER — só aí o JSON é escrito no disco.\n\n"
        f"Ficheiro de saída:\n  {out}\n",
        flush=True,
    )

    async with async_playwright() as p:
        browser = await _launch_visible_browser(p, launch_mode)
        try:
            context = await browser.new_context()
            page = await context.new_page()
            await page.goto(start_url, wait_until="domcontentloaded", timeout=120_000)
            print(
                "\n→ Com o login feito na janela do browser, volte ao terminal e confirme com ENTER.\n",
                flush=True,
            )
            await _wait_for_enter_to_save()
            try:
                await context.storage_state(path=str(out))
            except Exception as exc:
                print(f"ERRO ao gravar storage_state: {exc}", file=sys.stderr, flush=True)
                raise SystemExit(4) from exc
        finally:
            await browser.close()

    if not out.is_file():
        print(f"ERRO: não existe ficheiro após exportar: {out}", file=sys.stderr, flush=True)
        raise SystemExit(5)
    nbytes = out.stat().st_size
    print(f"OK: storage_state gravado em {out} ({nbytes} bytes)", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Exportar sessão Playwright para Meta.ai")
    ap.add_argument(
        "output",
        nargs="?",
        default=DEFAULT_STORAGE_STATE_PATH,
        type=Path,
        help=f"Caminho do JSON (default: {DEFAULT_STORAGE_STATE_PATH})",
    )
    ap.add_argument(
        "--url",
        default="https://www.meta.ai/create",
        help="URL inicial (default: https://www.meta.ai/create)",
    )
    ap.add_argument(
        "--browser",
        dest="launch_mode",
        choices=("auto", "bundled", "chrome", "msedge"),
        default="auto",
        help=(
            "auto = Chromium do Playwright e se falhar tenta Chrome instalado; "
            "bundled = só Chromium empacotado; chrome = só Google Chrome; msedge = só Microsoft Edge."
        ),
    )
    args = ap.parse_args()
    mode: LaunchMode = args.launch_mode  # type: ignore[assignment]
    asyncio.run(_run(args.output, args.url, launch_mode=mode))


if __name__ == "__main__":
    main()
