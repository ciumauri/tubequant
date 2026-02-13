# Scraper Scheduler — execução 1x a cada X dias

Módulo que controla a execução de scrapers (ex.: YouTube trending) **apenas quando** passou o intervalo configurado desde a última execução. Inclui lock de concorrência, histórico de runs e API admin.

---

## Como funciona

1. **Worker diário** (`workers/scrapers/daily_scheduler.py`) roda em loop a cada 24h (ex.: via Docker).
2. A cada ciclo ele chama **ScraperSchedulerService.run_scraper_if_needed(scraper_name, runner)**.
3. O scheduler:
   - Busca ou cria **scraper_settings** (intervalo em dias, last_run_at, is_enabled).
   - Se **is_enabled == false** → retorna status `disabled`.
   - Se **last_run_at** existe e ainda **não passou** `last_run_at + run_interval_days` → cria registro em **scraper_runs** com status `skipped` e retorna.
   - Adquire **lock** (Redis ou Postgres advisory). Se não conseguir → retorna `already_running`.
   - Cria **scraper_run** com status `running`, executa o **runner()**, atualiza para `success` ou `failed`, atualiza **last_run_at** e libera o lock.

Assim o scraping **não** roda toda vez que o worker roda; só quando o intervalo (ex.: 7 dias) tiver passado.

---

## Configuração

### Variáveis de ambiente

Adicione no `.env` (ou no painel do seu host):

```env
# Redis (opcional): lock distribuído. Se não definir ou ENABLE_REDIS=false, usa Postgres advisory lock.
ENABLE_REDIS=true
REDIS_URL=redis://redis:6379/0

# Intervalo padrão em dias para novos scrapers (ex.: 1x por semana).
DEFAULT_SCRAPER_INTERVAL_DAYS=7
```

### Tabelas (Alembic)

- **scraper_settings**: `scraper_name`, `run_interval_days`, `last_run_at`, `is_enabled`, `updated_at`.
- **scraper_runs**: `scraper_name`, `status`, `started_at`, `finished_at`, `duration_sec`, `items_collected`, `error_message`.

Migração: `012_add_scraper_scheduler_tables`.

---

## Como alterar o intervalo

1. **API Admin** (requer usuário com role ADMIN):
   ```http
   PATCH /api/admin/scrapers/{scraper_name}/interval
   Content-Type: application/json
   Authorization: Bearer <token>

   { "run_interval_days": 14 }
   ```
2. Ou alterar diretamente no banco na tabela `scraper_settings`.

---

## Como rodar manualmente (Run Now)

Endpoint admin que **ignora** o intervalo e executa na hora:

```http
POST /api/admin/scrapers/{scraper_name}/run-now
Authorization: Bearer <token>
```

Ex.: `POST /api/admin/scrapers/youtube_trending_scraper/run-now`

---

## Endpoints Admin (todos exigem JWT + role ADMIN)

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/api/admin/scrapers/status` | Lista scrapers com interval_days, last_run_at, enabled, next_run_at |
| GET | `/api/admin/scrapers/{scraper_name}/runs` | Histórico de execuções (recentes) |
| PATCH | `/api/admin/scrapers/{scraper_name}/interval` | Altera run_interval_days (body: `{"run_interval_days": 7}`) |
| PATCH | `/api/admin/scrapers/{scraper_name}/toggle` | Habilita/desabilita (body: `{"enabled": true\|false}`) |
| POST | `/api/admin/scrapers/{scraper_name}/run-now` | Força execução imediata |

---

## Lock: Redis vs Postgres

- **Redis** (se `REDIS_URL` definido e `ENABLE_REDIS=true`): usa `SET key value NX EX seconds`. Recomendado em ambiente com mais de um worker.
- **Fallback**: **Postgres advisory lock** (`pg_try_advisory_lock` / `pg_advisory_unlock`) com hash do `lock_key`. Usado quando Redis não está disponível.

Chave do lock: `lock:scraper:{scraper_name}`. TTL padrão: 1 hora.

---

## Docker

O `docker-compose.yml` inclui o serviço **worker_daily_scheduler**, que:

1. Sobe após o Postgres estar saudável.
2. Roda em loop: executa `workers/scrapers/daily_scheduler.py` e depois `sleep 86400` (24h).

Para subir sem o scheduler, não inclua o container `worker_daily_scheduler` no `docker-compose up`.

---

## Produto

O scraping (quando implementado) alimenta tabelas como **youtube_videos** e **youtube_topics**, usadas pelo Starter AI para recomendar nichos/subnichos e planos. Por padrão o intervalo é **7 dias** para manter custo baixo.
