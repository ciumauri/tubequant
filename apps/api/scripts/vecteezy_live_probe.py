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
import sys
from pathlib import Path

# apps/api no path
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import httpx

from app.core.database import SessionLocal
from app.services.stock_video_platform_settings_service import resolve_stock_video_config


def _mask(s: str, keep: int = 4) -> str:
    if not s or len(s) <= keep:
        return "(vazio)"
    return f"…{s[-keep:]}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Vecteezy API com credenciais do banco/.env")
    parser.add_argument("--term", default="ocean", help="Termo de pesquisa")
    parser.add_argument("--per-page", type=int, default=5)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        cfg = resolve_stock_video_config(db)
    finally:
        db.close()

    aid = cfg.vecteezy_account_id
    key = (cfg.vecteezy_api_key or "").strip()
    if aid is None or not key:
        print(
            "ERRO: sem Vecteezy configurado após merge BD+.env "
            "(vecteezy_account_id e vecteezy_api_key).",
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
