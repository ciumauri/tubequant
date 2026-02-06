# workers/analyzer

Lógica para calcular VPH (Views Per Hour) e detectar outliers.

- **VPH:** `(view_count_atual - view_count_anterior) / horas_decorridas` usando `metrics_history`.
- **Outlier:** vídeo com `last_vph` > 3× a média do canal (ex.: `avg_views_baseline / 24`).

Pode rodar como Celery task após cada coleta do scraper, ou em job periódico.
