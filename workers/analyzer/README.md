# workers/analyzer

Calcula VPH (Views Per Hour) por vídeo e marca outliers.

## Lógica

- **VPH:** para cada vídeo com pelo menos 2 registros em `metrics_history`, usa os 2 mais recentes:  
  `(view_count_atual - view_count_anterior) / horas_decorridas`.  
  Atualiza `videos.last_vph`.
- **Outlier:** `last_vph > 3 × (channel.avg_views_baseline / 24)`.  
  Atualiza `videos.is_outlier`.

## Uso

Na raiz do repositório, com `DATABASE_URL` no ambiente (ou `.env`):

```bash
PYTHONPATH=apps/api python workers/analyzer/run.py
```

Recomendado rodar após o scraper (ex.: scraper a cada 1h, analyzer em seguida) para que `metrics_history` tenha dados e `avg_views_baseline` esteja preenchido.
