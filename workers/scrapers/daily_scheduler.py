#!/usr/bin/env python3
"""
Worker diário: executa scrapers agendados (ex: youtube_trending) apenas quando
o intervalo configurado (run_interval_days) tiver passado desde last_run_at.
Uso (na raiz do repositório):
  PYTHONPATH=apps/api python workers/scrapers/daily_scheduler.py
Requer DATABASE_URL. Opcional: REDIS_URL para lock distribuído.
"""
import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_API_PATH = os.path.join(_REPO_ROOT, "apps", "api")
if _API_PATH not in sys.path:
    sys.path.insert(0, _API_PATH)

from app.core.database import SessionLocal
from app.services.scraper_scheduler_service import ScraperSchedulerService

YOUTUBE_TRENDING_SCRAPER_NAME = "youtube_trending_scraper"


def youtube_trending_runner() -> int:
    """
    Runner do scraper de trending. Por enquanto stub que retorna 0.
    Futuro: chamar scraper que popula youtube_videos / youtube_topics para Starter AI.
    """
    # TODO: implementar YouTubeTrendingScraper.collect_trending() quando existir
    return 0


def main():
    db = SessionLocal()
    try:
        scheduler = ScraperSchedulerService(db)
        result = scheduler.run_scraper_if_needed(YOUTUBE_TRENDING_SCRAPER_NAME, youtube_trending_runner)
        print(f"[daily_scheduler] {result.scraper_name}: status={result.status}, executed={result.executed}, items={result.items_collected}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
