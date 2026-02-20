# Fase 0 — Auditoria Estrutural (Diagnóstico)

**Data:** 2026-02-19  
**Objetivo:** Mapa real da arquitetura atual (Starter, Pro e compartilhado) para suportar o plano de refatoração incremental.

---

## 1. Mapeamento Starter (leigo)

### 1.1 Scoring

| Onde | O quê |
|------|--------|
| `app/services/starter_service.py` | Classe **`ScoringEngine`** (linhas ~34–200+). Fórmula: `(Growth*0.35) + (Outlier*0.25) + (Monetization*0.25) + (LowCompetition*0.15)`. Métodos: `calculate_niche_score`, `_calculate_growth_score`, `_calculate_outlier_score`, `_calculate_monetization_score`, `_calculate_competition_score`. Depende de `Session`, `ChannelRepository`, `VideoRepository`, `NicheRepository`, `SubnicheRepository`, `NicheScoreRepository`, `SubnicheScoreRepository`, e de `UserChannelRepository` (import interno). |
| `workers/recommender/run.py` | Usa **`ScoringEngine(db)`** e repositórios de niche/subniche/channel/video/user_channel. Calcula scores e faz upsert em `niche_scores` e `subniche_scores`. Contém também lógica duplicada de “métricas por nicho” (`_category_matches_niche`, contagem de canais/vídeos). |

### 1.2 Classificação de nicho/subnicho

| Onde | O quê |
|------|--------|
| `app/services/niche_classifier.py` | **`NicheClassifier`**: keywords fixas por nicho/subnicho; classificação por título/descrição. Recebe `Session` e usa repositórios de niche/subnicho. |
| `app/services/starter_service.py` | `StarterService` instancia `NicheClassifier(db)` e usa em classificação de vídeos (batch/single). |

### 1.3 Geração de plano de conteúdo

| Onde | O quê |
|------|--------|
| `app/models/niche.py` | Modelos **`ContentPlan`** (user_id, niche_id, subniche_id, period_days, plan_json), **`UserProgress`**. |
| `app/services/starter_service.py` | `generate_content_plan()`, `_generate_plan_days()`, `_generate_milestones()`, `generate_day_variation()`. Monta estrutura de dias e milestones; usa `VideoFormat` (hook_template, cta_template, etc.). |
| `app/repositories/niche_repository.py` | `ContentPlanRepository`, `UserProgressRepository`. |
| `app/api/starter.py` | Endpoints que delegam ao `StarterService`: `generate_content_plan`, `content-plan/{id}/status`, progress, `content-plan/{id}/days/{day}/variation`. |

### 1.4 Blueprints / templates

| Onde | O quê |
|------|--------|
| `app/models/niche.py` | **`VideoFormat`**: hook_template, structure_json, cta_template, etc. |
| `app/repositories/niche_repository.py` | `VideoFormatRepository`. |
| `app/services/starter_service.py` | Uso de format ao montar dias do plano (`_generate_plan_days`). |
| `app/api/starter.py` | GET `/api/starter/subniches/{subniche_id}/formats` (formats por subnicho). |

### 1.5 Cache Starter

| Onde | O quê |
|------|--------|
| `app/services/cache_service.py` | `CacheService`, `StarterCacheService` (cache de recomendações). |
| `app/services/starter_service.py` | Usa `StarterCacheService` para recomendações. |

### 1.6 Arquivos listados (Starter)

- `app/services/starter_service.py` — orquestração Starter + ScoringEngine
- `app/services/niche_classifier.py` — NicheClassifier
- `app/services/cache_service.py` — cache recomendações
- `app/api/starter.py` — rotas `/api/starter/*`
- `app/repositories/niche_repository.py` — Niche, Subniche, Scores, VideoFormat, ContentPlan, UserProgress
- `app/repositories/video_repository.py` — vídeos, outliers
- `app/repositories/user_channel_repository.py` — usado pelo ScoringEngine
- `app/repositories/channel_repository.py` — usado pelo ScoringEngine
- `app/models/niche.py` — Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress
- `app/schemas/starter.py` — DTOs
- `workers/recommender/run.py` — worker de scores (ScoringEngine + repos)
- `workers/content_planner/run.py` — StarterService, ContentPlanRepository

---

## 2. Mapeamento Pro (creator)

### 2.1 Dashboard

| Onde | O quê |
|------|--------|
| `app/api/dashboard.py` | Rotas `/api/dashboard/*`: summary, outliers, scraped-videos (filtros, niches, países), refresh, **insights**, **stats/video-types**, timeline, channel-comparison, export CSV. |
| Lógica em controller | Em **`get_insights`** e **`get_video_type_stats`**: uso direto de `select()`, `db.execute()`, `db.scalar()` e repositórios dentro do endpoint; critérios de “improving/stable/declining” (views_7d) no controller. |
| Serviços | `JobsService` (refresh); repositórios: `ChannelRepository`, `VideoRepository`, `ChannelSnapshotRepository`, `ScrapedYouTubeRepository`. |

### 2.2 Descoberta de canais

| Onde | O quê |
|------|--------|
| `app/api/discovery.py` | `/api/discovery`: search, trending, recommendations (YouTube API; exige API key do usuário). |
| `app/services/channel_discovery.py` | Lógica de descoberta. |

### 2.3 Rastreador / canais

| Onde | O quê |
|------|--------|
| `app/api/channels.py` | CRUD e gestão de canais rastreados. |
| `app/repositories/channel_repository.py`, `app/repositories/video_repository.py` | Persistência. |
| `app/services/channel_service.py` | Serviço de canais. |

### 2.4 Ranking

| Onde | O quê |
|------|--------|
| `app/services/ranking_service.py` | Grade de canal (crescimento 7d/30d, engajamento, consistência, qualidade). Usado por ranking de canais (Pro), não por nichos Starter. |
| Rotas | Ranking de canais provavelmente em `channels` ou endpoint dedicado (confirmar no router). |

### 2.5 Explorar nichos (compartilhado / Pro no front)

| Onde | O quê |
|------|--------|
| `app/api/niches.py` | `/api/niches/explore` e outros. |
| `app/services/niche_service.py` | Serviço de nichos (explore). |

### 2.6 Earnings

| Onde | O quê |
|------|--------|
| `app/api/earnings.py` | Endpoints de estimativa de ganhos. Contém `db.execute(text("SELECT datetime('now')"))` (SQL direto no endpoint). |
| `app/services/earnings_estimator.py`, `app/services/advanced_earnings_estimator.py` | Cálculos. |

### 2.7 Gerador de conteúdo (LLM) — compartilhado

| Onde | O quê |
|------|--------|
| `app/api/llm.py` | `/api/llm`: providers, configs, test-connection, generate-script, generate-titles, generate-ideas. |
| `app/api/starter.py` | Também expõe generate-script, generate-titles, generate-ideas e llm-configs, llm-usage (delega ao StarterService). |
| `app/services/hybrid_llm_service.py` | **`HybridLLMService`** (BYOK: OpenAI, Gemini, Groq, Anthropic). Único serviço LLM; usado por Starter e por rotas LLM. |
| `app/models/llm_config.py` | UserLLMConfig, LLMUsageLog. |

### 2.8 Plano (subscription_plan) e Pro

| Onde | O quê |
|------|--------|
| `app/models/user.py` | Campo `subscription_plan` (default `"starter"`), `trial_ends_at`. |
| `app/api/auth.py` | Devolve subscription_plan e trial no payload. |
| `app/services/auth_service.py` | Define plano e trial no registro. |
| Backend | **Não há** restrição de rota por plano; separação Starter vs Pro é **visual no front** (sidebar). |

### 2.9 Workers que alimentam Pro (dados)

| Worker | O quê |
|--------|--------|
| `workers/scrapers/run.py` | Coleta vídeos dos canais rastreados; atualiza `avg_views_baseline` no canal. |
| `workers/scrapers/daily_scheduler.py` | Agenda scrapers (ex.: youtube_trending). |
| `workers/analyzer/run.py` | Calcula VPH e marca outliers (`last_vph > 3 * (avg_views_baseline/24)`); atualiza `last_vph`, `is_outlier`. |

---

## 3. Shared (comum aos dois perfis)

| Área | Arquivos / responsabilidade |
|------|-----------------------------|
| Auth | `app/api/auth.py`, `app/services/auth_service.py`, `app/core/auth.py`, `app/api/dependencies.py` (get_current_user). |
| Config / DB | `app/core/config.py`, `app/core/database.py`, `app/core/db_compat.py`. |
| LLM | `app/services/hybrid_llm_service.py`, `app/models/llm_config.py`; exposto em `app/api/llm.py` e em `app/api/starter.py` (StarterService usa HybridLLMService). |
| Hybrid config | `app/api/hybrid_config.py`, `app/services/hybrid_data_service.py`, `app/models/hybrid_config.py`. |
| Infra / health | `app/api/infrastructure.py` (contém `db.execute(text("SELECT 1"))`, `text("SELECT datetime('now')")`). |
| Admin | `app/api/admin.py`, `app/api/admin_scraper.py`. |
| Cache API | `app/api/cache.py`. |
| Google OAuth | `app/api/google_oauth.py` (contém `db.query(User).filter_by(...)` no controller). |

---

## 4. Grafo de dependências (resumido)

### 4.1 Endpoints → Serviços → Repositórios

- **`/api/starter/*`** → `StarterService` → NicheRepository, SubnicheRepository, NicheScoreRepository, SubnicheScoreRepository, VideoFormatRepository, ContentPlanRepository, UserProgressRepository, VideoRepository, CacheService, NicheClassifier, HybridLLMService.
- **`/api/dashboard/*`** → em parte direto para ChannelRepository, VideoRepository, ChannelSnapshotRepository, ScrapedYouTubeRepository, JobsService; em parte **lógica + SQL no próprio controller** (insights, video-types).
- **`/api/discovery/*`** → ChannelDiscovery (e YouTube API).
- **`/api/channels/*`** → ChannelService / ChannelRepository, VideoRepository.
- **`/api/niches/*`** → NicheService / NicheRepository.
- **`/api/earnings/*`** → earnings_estimator; **SQL no controller** (datetime).
- **`/api/llm/*`** → HybridLLMService, LLM configs.

### 4.2 Workers → Serviços / Repositórios

- **recommender** → ScoringEngine (starter_service), NicheRepository, SubnicheRepository, NicheScoreRepository, SubnicheScoreRepository, ChannelRepository, VideoRepository, UserChannelRepository. Contém **lógica duplicada** de matching categoria–nicho e métricas.
- **content_planner** → StarterService, ContentPlanRepository, NicheScoreRepository, SubnicheScoreRepository, UserRepository.
- **scrapers** → ChannelRepository, VideoRepository, `youtube_videos.fetch_channel_videos`.
- **analyzer** → VideoRepository (métricas, list_videos_with_channel; atualiza last_vph, is_outlier).

---

## 5. Relatório de acoplamento e problemas

### 5.1 Lógica de negócio em controllers

- **`app/api/starter.py`**: Em `get_niches`, ordenação e montagem de `NicheWithScore` são feitas no controller (loop sobre scores, sort por sort_by/order). O restante delega ao service.
- **`app/api/dashboard.py`**: `get_insights` e `get_video_type_stats` contêm queries SQL (`select`, `db.execute`, `db.scalar`) e regras (ex.: improving/stable/declining por views_7d) dentro do endpoint.

### 5.2 Queries SQL / acesso a DB dentro de endpoints

- **`app/api/dashboard.py`**: `select(func.count())`, `select(Channel, func.avg(Video.last_vph))`, `db.execute(top_channel_stmt)`, `db.scalar(shorts_stmt)` em get_insights e get_video_type_stats.
- **`app/api/earnings.py`**: `db.execute(text("SELECT datetime('now')"))`.
- **`app/api/infrastructure.py`**: `db.execute(text("SELECT datetime('now')"))`, `db.execute(text("SELECT 1"))`.
- **`app/api/google_oauth.py`**: `db.query(User).filter_by(email=email).first()`.

### 5.3 Cálculos / lógica duplicados

- **ScoringEngine** está em `starter_service.py`; o **worker recommender** importa ScoringEngine mas também replica lógica de “canais do nicho” e métricas (get_all_with_categories, _category_matches_niche). Centralizar em um único motor (Fase 3 do plano) elimina duplicação.
- Fórmula de opportunity score está documentada no worker e implementada no ScoringEngine; alteração de pesos hoje exige tocar em um único lugar no código, mas o worker depende diretamente do módulo starter_service.

### 5.4 Dependências circulares

- Não foi detectada dependência circular óbvia entre módulos. StarterService usa NicheClassifier, CacheService, HybridLLMService; esses não importam StarterService.

### 5.5 Resumo para refatoração

| Problema | Onde | Ação sugerida (Fase 1+) |
|----------|------|---------------------------|
| Lógica + SQL no controller | dashboard (insights, video-types) | Mover para use cases / services; endpoints só orquestram. |
| SQL direto no endpoint | earnings, infrastructure, google_oauth | Mover para repositório ou serviço (ex.: health check, timestamp). |
| Ordenação/montagem no controller | starter get_niches | Mover para use case “get_niche_ranking” ou StarterService. |
| Worker com lógica de métricas duplicada | recommender | Worker só chamar ScoringEngine/Calculator; métricas só no domínio Starter. |
| ScoringEngine acoplado a Session/repos | starter_service | Extrair para starter/domain com interfaces (Fase 1/3). |

---

## 6. Critério de conclusão Fase 0

✔ **Documento com mapa real da arquitetura atual (Starter, Pro e compartilhado).**

Este arquivo cumpre o critério. Próximo passo: **Fase 1 — Isolamento dos domínios Starter e Pro** (criar pastas `starter/`, `pro/`, `shared/` e migrar serviços conforme plano).
