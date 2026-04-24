#!/usr/bin/env python3
"""
Entry point: aplica tarefa JSON, regista resultado em scraped_assets.
Uso: python workers/asset_scraper/run.py [caminho/task.json]
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_API = REPO / "apps" / "api"
if str(_API) not in sys.path:
    sys.path.insert(0, str(_API))

try:
    from dotenv import load_dotenv

    env_file = _API / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=False)
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("asset_scraper")

TASK_SCHEMA = "asset_scrape_task"
TASK_VERSION = 1
ALLOWED_SOURCE = "mixkit"


def main() -> int:
    from app.core.database import SessionLocal
    from app.services.asset_scraper_service import run_scrape

    path = Path(sys.argv[1] if len(sys.argv) > 1 else "task.json")
    if not path.is_file():
        logger.error("Ficheiro de tarefa inexistente: %s", path)
        return 2
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if (data or {}).get("schema") != TASK_SCHEMA:
        logger.error("schema esperado: %r", TASK_SCHEMA)
        return 2
    if int((data or {}).get("version", 0)) != TASK_VERSION:
        logger.error("version esperada: %s", TASK_VERSION)
        return 2
    source = (data.get("source") or "").strip().lower()
    if source != ALLOWED_SOURCE:
        logger.error("source Fase 1: %r", ALLOWED_SOURCE)
        return 2
    query = (data.get("query") or "").strip()
    if not query:
        logger.error("query vazia")
        return 2

    db = SessionLocal()
    try:
        r = run_scrape(db, source_id=source, query_raw=query)
        out = {
            "ok": True,
            "source_id": r.source_id,
            "query_normalized": r.query_normalized,
            "cached": r.cached,
            "public_url": r.public_url,
            "source_page_url": r.source_page_url,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:
        logger.exception("Falha: %s", e)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
