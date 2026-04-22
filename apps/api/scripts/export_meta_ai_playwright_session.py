#!/usr/bin/env python3
"""
Abre o Chromium do Playwright (com janela), carrega meta.ai/create e grava storage_state em JSON.

IMPORTANTE: fazer login no Chrome ou Firefox “normal” NÃO cria este ficheiro — são perfis
separados. Tem de fazer login na janela que ESTE script abre (Chromium do Playwright) e,
no terminal, prima ENTER para exportar.

Uso (na máquina onde consegue fazer login na Meta):
  Na raiz do repo: make meta-ai-login
  # Ou em apps/api: python scripts/export_meta_ai_playwright_session.py
  # Por defeito grava em apps/api/meta_ai/meta_ai_session.json (pasta meta_ai/)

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
DEFAULT_STORAGE_STATE_PATH = _API_ROOT / "meta_ai" / "meta_ai_session.json"

# Alinhar com ``MetaAiPlaywrightAdapter`` (``playwright_adapter.py``): mesma UA/viewport reduz surpresas na Meta.
_EXPORT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _export_chromium_args() -> list[str]:
    """Evita que a Meta trate o browser como bot e recuse cookies de sessão estáveis."""
    return ["--disable-blink-features=AutomationControlled"]


async def _wait_meta_composer_visible(page, *, timeout_ms: int) -> None:
    """Um alvo único: Meta duplica data-testid (textarea + Lexical contenteditable)."""
    ce = page.locator('[data-testid="composer-input"][contenteditable="true"]')
    ta = page.locator('textarea[data-testid="composer-input"]')
    try:
        await ce.first.wait_for(state="visible", timeout=timeout_ms)
        return
    except Exception:
        pass
    await ta.first.wait_for(state="visible", timeout=timeout_ms)


def _normalize_output_path(raw: Path) -> Path:
    """
    Caminhos relativos são sempre relativos a ``apps/api`` (directório do pacote),
    não ao cwd do terminal — assim ``meta_ai/...`` não cai na raiz do monorepo por engano.
    """
    if raw.is_absolute():
        return raw.resolve()
    return (_API_ROOT / raw).resolve()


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
    args = _export_chromium_args()
    if mode == "bundled":
        return await p.chromium.launch(headless=False, args=args)
    if mode == "chrome":
        return await p.chromium.launch(headless=False, channel="chrome", args=args)
    if mode == "msedge":
        return await p.chromium.launch(headless=False, channel="msedge", args=args)
    try:
        return await p.chromium.launch(headless=False, args=args)
    except Exception as exc:
        print(
            f"Não foi possível abrir o Chromium do Playwright ({exc!s}).\n"
            "A tentar o Google Chrome instalado no sistema (ex.: apt install google-chrome-stable)…\n",
            file=sys.stderr,
            flush=True,
        )
        try:
            return await p.chromium.launch(headless=False, channel="chrome", args=args)
        except Exception as exc2:
            print(
                "Também falhou abrir o Chrome do sistema.\n"
                "Corra: python3 -m playwright install chromium\n"
                "Em Linux pode faltar: sudo python3 -m playwright install-deps chromium\n",
                file=sys.stderr,
                flush=True,
            )
            raise SystemExit(2) from exc2


async def _finalize_storage_state(page, context, start_url: str, out: Path) -> None:
    """
    Recarrega a URL de criação e espera o compositor — sem isto, ``storage_state`` pode
    ser gravado antes dos cookies de login estarem estáveis (ou com UI ainda no ecrã de login).
    """
    print("\n→ A sincronizar a página antes de gravar cookies…", flush=True)
    try:
        await page.goto(start_url, wait_until="load", timeout=120_000)
    except Exception as exc:
        print(f"AVISO: falha ao recarregar {start_url}: {exc}", file=sys.stderr, flush=True)

    try:
        await _wait_meta_composer_visible(page, timeout_ms=90_000)
        print("→ Campo de criação visível (sessão reconhecida). A gravar JSON…", flush=True)
    except Exception:
        print(
            "AVISO: o campo de criação não apareceu a tempo. "
            "O ficheiro será gravado na mesma; se o worker disser login_required, "
            "volte a correr o export com login completo na página de criar ou use --auto.",
            file=sys.stderr,
            flush=True,
        )
    await asyncio.sleep(1.5)
    await context.storage_state(path=str(out))
    # Alinhar com storage_state_init (640): API + meta_ai_worker no Docker leem o mesmo ficheiro (mesmo uid/gid).
    try:
        os.chmod(str(out), 0o640)
    except OSError:
        pass


async def _run(
    out: Path,
    start_url: str,
    *,
    launch_mode: LaunchMode,
    auto_when_composer: bool,
) -> None:
    try:
        from playwright.async_api import async_playwright
    except ImportError as e:
        print("Instale Playwright: pip install playwright && playwright install chromium", file=sys.stderr)
        raise SystemExit(1) from e

    out = _normalize_output_path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    _warn_if_no_gui()

    if auto_when_composer:
        print(
            "\n"
            "Modo --auto: faça login na janela. O JSON grava-se quando o campo de criação "
            "aparecer (até 10 min).\n\n"
            f"Ficheiro de saída:\n  {out}\n",
            flush=True,
        )
    else:
        print(
            "\n"
            "Fluxo: 1) janela do browser abre 2) login na Meta nessa janela até ver a página de criar\n"
            " 3) volte ao terminal e prima ENTER — antes de gravar, a página recarrega e confirma o compositor.\n\n"
            f"Ficheiro de saída:\n  {out}\n",
            flush=True,
        )

    async with async_playwright() as p:
        browser = await _launch_visible_browser(p, launch_mode)
        try:
            context = await browser.new_context(
                viewport={"width": 1280, "height": 720},
                user_agent=_EXPORT_UA,
                locale="en-US",
            )
            page = await context.new_page()
            await page.goto(start_url, wait_until="domcontentloaded", timeout=120_000)
            if auto_when_composer:
                print(
                    "\n→ Aguardando login (campo de criação visível)…\n",
                    flush=True,
                )
                try:
                    await _wait_meta_composer_visible(page, timeout_ms=600_000)
                except Exception as exc:
                    print(f"ERRO: timeout à espera do compositor: {exc}", file=sys.stderr, flush=True)
                    raise SystemExit(6) from exc
                await asyncio.sleep(2.0)
            else:
                print(
                    "\n→ Quando estiver na página de criar **já logado**, volte ao terminal e prima ENTER.\n",
                    flush=True,
                )
                await _wait_for_enter_to_save()
            try:
                await _finalize_storage_state(page, context, start_url, out)
            except Exception as exc:
                print(f"ERRO ao gravar storage_state: {exc}", file=sys.stderr, flush=True)
                raise SystemExit(4) from exc
        finally:
            await browser.close()

    if not out.is_file():
        print(f"ERRO: não existe ficheiro após exportar: {out}", file=sys.stderr, flush=True)
        raise SystemExit(5)
    nbytes = out.stat().st_size
    print(
        f"OK: storage_state gravado ({nbytes} bytes)\n"
        f"   Caminho absoluto:\n   {out}\n"
        "   (Relativos ao script contam sempre a partir de apps/api → pasta meta_ai/ no sítio certo.)",
        flush=True,
    )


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
    ap.add_argument(
        "--auto",
        dest="auto_when_composer",
        action="store_true",
        help=(
            "Gravar automaticamente quando o campo de criação estiver visível (útil se ENTER gravava cedo demais). "
            "Espera até 10 minutos pelo login."
        ),
    )
    args = ap.parse_args()
    mode: LaunchMode = args.launch_mode  # type: ignore[assignment]
    asyncio.run(
        _run(
            args.output,
            args.url,
            launch_mode=mode,
            auto_when_composer=args.auto_when_composer,
        )
    )


if __name__ == "__main__":
    main()
