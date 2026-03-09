#!/usr/bin/env python3
"""
Worker scraper: coleta vídeos recentes de cada canal rastreado e grava em videos + metrics_history.
Uso (na raiz do repositório):
  PYTHONPATH=apps/api python workers/scrapers/run.py
Requer DATABASE_URL e YOUTUBE_API_KEY no ambiente (ou .env).
"""
import os
import sys

# Permite importar app quando rodando da raiz do repo
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_API_PATH = os.path.join(_REPO_ROOT, "apps", "api")
if _API_PATH not in sys.path:
    sys.path.insert(0, _API_PATH)

from app.core.database import SessionLocal
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository
from app.services.youtube_videos import fetch_channel_videos
from app.utils.youtube_api import get_youtube_api_key_for_channel

MAX_VIDEOS_PER_CHANNEL = 50


def main():
    db = SessionLocal()
    try:
        channel_repo = ChannelRepository(db)
        video_repo = VideoRepository(db)
        channels = channel_repo.list_all_tracked()
        if not channels:
            print("Nenhum canal rastreado.")
            return

        total_videos = 0
        total_metrics = 0
        errors = []

        for channel in channels:
            api_key = get_youtube_api_key_for_channel(db, channel.id)
            try:
                items = fetch_channel_videos(
                    channel.id, api_key=api_key, max_results=MAX_VIDEOS_PER_CHANNEL
                )
            except Exception as e:
                errors.append(f"{channel.id}: {e}")
                continue

            for item in items:
                try:
                    video_repo.create_or_update(
                        item["id"],
                        channel.id,
                        title=item.get("title"),
                        published_at=item.get("published_at"),
                        thumbnail_url=item.get("thumbnail_url"),
                        total_views=item.get("view_count", 0),
                    )
                    video_repo.add_metrics_record(item["id"], item.get("view_count", 0))
                    total_videos += 1
                    total_metrics += 1
                except Exception as e:
                    errors.append(f"video {item.get('id')}: {e}")

            # Atualiza avg_views_baseline do canal (média dos últimos 10–20 vídeos)
            if items:
                recent = items[:20]
                views = [i.get("view_count", 0) or 0 for i in recent]
                if views:
                    channel.avg_views_baseline = sum(views) / len(views)
                    channel_repo.update(channel)

        print(f"Canais processados: {len(channels)}")
        print(f"Vídeos criados/atualizados: {total_videos}")
        print(f"Registros de métricas: {total_metrics}")
        if errors:
            print("Erros:", errors[:10], "..." if len(errors) > 10 else "")
    finally:
        db.close()


if __name__ == "__main__":
    main()
