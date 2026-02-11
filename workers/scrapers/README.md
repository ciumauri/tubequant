# workers/scrapers

Coleta vídeos recentes de cada canal rastreado via YouTube Data API v3.

## O que faz

- Lista canais em `channels` (todos os rastreados).
- Para cada canal: busca até 50 vídeos mais recentes (`search.list` + `videos.list`).
- Cria ou atualiza registros em `videos` (id, title, published_at, thumbnail_url, total_views).
- Insere um registro em `metrics_history` (video_id, view_count, collected_at) para cada vídeo.
- Atualiza `channels.avg_views_baseline` com a média de views dos últimos 20 vídeos (para o analyzer).

## Uso

Na raiz do repositório, com `DATABASE_URL` e `YOUTUBE_API_KEY` no ambiente (ou `.env`):

```bash
PYTHONPATH=apps/api python workers/scrapers/run.py
```

Pode ser agendado via cron (ex.: a cada 1–2h) para acumular métricas e permitir cálculo de VPH.

## Docker

O `docker-compose.yml` inclui o serviço **workers**, que roda scraper e analyzer em sequência a cada 2h. Para subir sem os workers: `docker-compose up -d postgres api web`.
