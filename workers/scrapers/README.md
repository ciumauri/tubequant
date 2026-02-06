# workers/scrapers

Scripts de coleta via YouTube Data API (e eventualmente scraping).

- Buscar metadados de canais (title, thumbnail, sub_count).
- Buscar vídeos de um canal e view_count.
- Inserir/atualizar em `channels`, `videos`, `metrics_history`.

Podem rodar como Celery tasks ou cron, consumindo a mesma `DATABASE_URL` e modelos do `apps/api`.
