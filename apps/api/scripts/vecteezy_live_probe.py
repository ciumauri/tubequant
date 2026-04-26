#!/usr/bin/env python3
"""
Teste real contra api.vecteezy.com usando credenciais do **merge BD + .env**
(``resolve_stock_video_config`` — mesma lógica do worker).

Executar na pasta ``apps/api`` (onde está o .env típico):

  cd apps/api && python scripts/vecteezy_live_probe.py

Opcional: ``python scripts/vecteezy_live_probe.py --term "abstract technology"``
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# apps/api no path
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
except ImportError:
    pass

import httpx

from app.services.stock_video_platform_settings_service import resolve_stock_video_config


def _mask(s: str, keep: int = 4) -> str:
    if not s or len(s) <= keep:
        return "(vazio)"
    return f"…{s[-keep:]}"


def _resolve_vecteezy() -> tuple[int | None, str]:
    """Merge BD + .env; se a BD falhar, usa só ``VECTEEZY_*`` do ambiente (útil para probe local)."""
    try:
        from app.core.database import SessionLocal

        db = SessionLocal()
        try:
            cfg = resolve_stock_video_config(db)
        finally:
            db.close()
        return cfg.vecteezy_account_id, (cfg.vecteezy_api_key or "").strip()
    except Exception as exc:  # noqa: BLE001 — probe: queremos continuar com .env
        print(f"AVISO: não foi possível ler a BD ({type(exc).__name__}); uso só VECTEEZY_* do .env.", file=sys.stderr)
        raw_aid = (os.getenv("VECTEEZY_ACCOUNT_ID") or "").strip()
        key = (os.getenv("VECTEEZY_API_KEY") or "").strip()
        try:
            aid = int(raw_aid) if raw_aid else None
        except ValueError:
            aid = None
        return aid, key


def _vecteezy_extensions(file_types: list) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for ft in file_types or []:
        if not isinstance(ft, dict):
            continue
        e = (ft.get("extension") or "").strip().lower()
        if not e or e in seen:
            continue
        seen.add(e)
        out.append(e)
    if "mp4" in out:
        out.remove("mp4")
        return ["mp4"] + out
    return out if out else ["mp4"]


def _run_download_probe(
    client: httpx.Client,
    aid: int,
    headers: dict[str, str],
    *,
    term: str,
) -> None:
    """Lista vídeo (como o worker) e tenta ``download_info`` + ``download`` no 1.º recurso."""
    base = f"https://api.vecteezy.com/v2/{aid}/resources"
    params = {
        "term": term,
        "content_type": "video",
        "per_page": 5,
        "page": 1,
        "duration": "2_120",
        "ai_generated": True,
        "orientation": "horizontal",
    }
    r = client.get(base, headers=headers, params=params, timeout=30.0)
    print("=== TESTE DE DOWNLOAD (1.º vídeo da listagem worker-like) ===")
    print(f"GET {base}?…  → HTTP {r.status_code}")
    body = r.json() if r.content else {}
    resources = body.get("resources") if isinstance(body, dict) else None
    if not isinstance(resources, list) or not resources:
        print("Sem recursos na listagem; não há o que descarregar.")
        if isinstance(body, dict) and body.get("errors"):
            print(f"errors: {body.get('errors')}")
        return
    first = resources[0]
    if not isinstance(first, dict) or first.get("id") is None:
        print("Resposta inválida.")
        return
    rid = int(first["id"])
    print(f"resource_id={rid}")

    dr = client.get(f"{base}/{rid}", headers=headers, timeout=30.0)
    print(f"GET …/resources/{rid} → HTTP {dr.status_code}")
    detail = dr.json() if dr.content else {}
    fm = detail.get("file_metadata") if isinstance(detail, dict) else None
    if not isinstance(fm, dict):
        fm = {}
    sizes = fm.get("available_download_sizes") or []
    file_types = fm.get("available_file_types") or []
    print(f"available_download_sizes: {json.dumps(sizes, ensure_ascii=False)[:1200]}")
    print(f"available_file_types: {json.dumps(file_types, ensure_ascii=False)[:800]}")

    exts = _vecteezy_extensions(file_types if isinstance(file_types, list) else [])
    for ext in exts:
        info_url = f"https://api.vecteezy.com/v2/{aid}/resources/{rid}/download_info"
        ir = client.get(info_url, headers=headers, params={"file_type": ext}, timeout=30.0)
        ib = ir.json() if ir.content else {}
        print(f"\n--- download_info file_type={ext!r} → HTTP {ir.status_code} body={ib!r}")
        if isinstance(ib, dict) and isinstance(ib.get("file_size"), int):
            print(
                "    (Nota: em testes reais, ``file_size`` aqui é tamanho do ficheiro em **bytes**, "
                "não o parâmetro ``file_size`` do GET /download.)"
            )

        dl_url = f"https://api.vecteezy.com/v2/{aid}/resources/{rid}/download"
        # OpenAPI: file_size opcional se um único formato; testar sem parâmetro.
        size_try: list[str | None] = [None]
        for s in ("small", "medium", "large", "x-large", "original", "compressed"):
            size_try.append(s)

        for fs in size_try:
            params: dict[str, str] = {"file_type": ext}
            if fs is not None:
                params["file_size"] = fs
            pr = client.get(
                dl_url,
                headers=headers,
                params=params,
                timeout=60.0,
            )
            pb = {}
            try:
                pb = pr.json() if pr.content else {}
            except json.JSONDecodeError:
                pb = {"_raw": (pr.text or "")[:500]}
            ok = pr.status_code == 200 and (pb.get("url") or pb.get("download_status_url"))
            fs_disp = fs if fs is not None else "(omitido)"
            print(f"    GET download file_type={ext!r} file_size={fs_disp!r} → HTTP {pr.status_code} keys={list(pb.keys()) if isinstance(pb, dict) else 'n/a'}")
            if pr.status_code == 422 and isinstance(pb, dict) and pb.get("errors"):
                print(f"       errors: {pb.get('errors')}")
            if ok:
                print(f"       ✓ URL ou status_url presente (primeiros 120 chars da url): {str(pb.get('url') or '')[:120]}")
                return
    print("\nNenhuma combinação download devolveu URL/status neste recurso.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Vecteezy API com credenciais do banco/.env")
    parser.add_argument("--term", default="ocean", help="Termo de pesquisa")
    parser.add_argument("--per-page", type=int, default=5)
    parser.add_argument(
        "--test-download",
        action="store_true",
        help="Após as sondagens, testa download_info + download no 1.º vídeo (params como o worker).",
    )
    args = parser.parse_args()

    aid, key = _resolve_vecteezy()
    if aid is None or not key:
        print(
            "ERRO: sem Vecteezy (vecteezy_account_id + vecteezy_api_key no merge BD+.env ou VECTEEZY_* no ambiente).",
            file=sys.stderr,
        )
        return 1

    base = f"https://api.vecteezy.com/v2/{aid}/resources"
    headers = {"Authorization": f"Bearer {key}"}

    print(f"account_id={aid}  api_key={_mask(key)}")
    print(f"GET {base}")
    print()

    probes: list[tuple[str, dict]] = [
        (
            "1) vídeo (sem ai_generated) — igual pipeline antigo parcial",
            {
                "term": args.term,
                "content_type": "video",
                "per_page": args.per_page,
                "page": 1,
            },
        ),
        (
            "2) vídeo + ai_generated + duration=2_120 + horizontal (defeito worker landscape)",
            {
                "term": args.term,
                "content_type": "video",
                "per_page": args.per_page,
                "page": 1,
                "duration": "2_120",
                "ai_generated": True,
                "orientation": "horizontal",
            },
        ),
        (
            "3) vídeo + ai_generated=true + duration=2_120 (legado; pode esvaziar)",
            {
                "term": args.term,
                "content_type": "video",
                "per_page": args.per_page,
                "page": 1,
                "duration": "2_120",
                "ai_generated": True,
            },
        ),
    ]

    with httpx.Client(timeout=30.0) as client:
        for label, params in probes:
            r = client.get(base, headers=headers, params=params)
            body: dict = {}
            try:
                body = r.json()
            except json.JSONDecodeError:
                pass
            resources = body.get("resources") if isinstance(body, dict) else None
            n = len(resources) if isinstance(resources, list) else -1
            errs = body.get("errors") if isinstance(body, dict) else None
            print(f"{label}")
            print(f"   HTTP {r.status_code}  resources={n}")
            if errs:
                print(f"   errors: {errs}")
            if isinstance(resources, list) and resources:
                for i, res in enumerate(resources[: args.per_page]):
                    if not isinstance(res, dict):
                        continue
                    ag = res.get("ai_generated")
                    dim = (res.get("dimensions") or {}) if isinstance(res.get("dimensions"), dict) else {}
                    w, h = dim.get("width"), dim.get("height")
                    print(f"   [{i}] id={res.get('id')} ai_generated={ag!r} dimensions={w}x{h}")
            print()

        if args.test_download:
            _run_download_probe(client, aid, headers, term=args.term)
            print()

    print("Equivalente curl (coloque a chave no ambiente; não commite):")
    print(
        f'  export VECTEEZY_ACCOUNT_ID="{aid}"\n'
        f'  export VECTEEZY_API_KEY="***"\n'
        f'  curl -sS -H "Authorization: Bearer $VECTEEZY_API_KEY" \\\n'
        f'    "{base}?term={args.term}&content_type=video&per_page={args.per_page}&page=1&duration=2_120&ai_generated=true&orientation=horizontal"'
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
