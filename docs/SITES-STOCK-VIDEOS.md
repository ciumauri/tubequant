# Sites de stock sem API — Arquitetura *Shadow Asset Scraper*

Documento de **arquitetura e plano de implementação**, agora com **Fase 1** mínima no repositório (tabela `scraped_assets`, Mixkit via HTTP, `FEATURE_SCRAPER_BROLL`, `GET/POST` `/api/admin/asset-scraper/*`, worker `workers/asset_scraper/`). Continua a alinhar a visão (Mix de fontes, volume ~4 vídeos/semana) com `workers/`, B-roll em `apps/api` e o pipeline Pexels/Pixabay existente.

**Última revisão:** 2026-04

---

## 1. Objetivo

- Incluir **fontes de B-roll** que **não expõem API** pública (ex.: catálogos com embed `<video>`, listagens HTML), sem acoplar o layout de cada site à **renderização** (RunPod / `generate-from-json` / `stock_video_worker`).
- O pipeline oficial continua a preferir **APIs estáveis** (Pexels, Pixabay) — ver [`STOCK_VIDEO_PIPELINE.md`](./STOCK_VIDEO_PIPELINE.md) e `StockBrollProvider` na API. O *scraper* entra como **terceira linha** (“Mix de fontes”).

---

## 2. Princípios

| Princípio | Detalhe |
|-----------|---------|
| **Isolamento** | Troca de seletor CSS / DOM num site **não** derruba o `VideoAssembler`; o scraper publica **URL pública** ou **path de object storage** + metadados. |
| **Assíncrono** | Scraping em tempo real na fase de render = gargalo. Modelo: **job** (fila) → **estado** (pending / done / failed), igual ao padrão de outros workers. |
| **Cache** | Antes de abrir o browser, consultar **tabela de cache** (`query` + `source` + *hash* do result). |
| **Jurídico / ToS** | Só automação e armazenamento alinhados à **licença e termos** de cada site. Este doc não descreve contornar paywalls. |

---

## 3. Onde o TubeQuant “encaixa” hoje (referência)

| Peça | Local típico |
|------|----------------|
| Worker de stock (API Pexels/Pixabay) | `workers/stock_video_worker.py` + `services/stock_video/*` |
| B-roll resolvido na **API** (Pexels/Pixabay/Vecteezy) | `apps/api/app/video/infrastructure/stock_broll_provider.py`, `stock_video_platform_settings_service.py` |
| Pipelines a não quebrar | `docs/STOCK_VIDEO_PIPELINE.md`, `docs/VIDEO_GENERATION_JSON.md` |
| Scraper **YouTube** (Data API) | `workers/scrapers/` (padrão: `run.py`, agendamento) — **diferente** de stock sem API, mas o mesmo *estilo* de processo. |

A nova peça reutiliza a ideia **Worker + tarefa JSON + lock** (`workers/worker_utils.py`).

---

## 4. Arquitetura proposta (alto nível)

```
                    ┌─────────────────────┐
  Roteiro / cena   │  apps/api (FastAPI) │
  precisa B-roll   │  StockVideoPipeline  │
  + keyword        │  + estratégia "mix"  │
                    └──────────┬──────────┘
                               │
         ┌─────────────────────┼─────────────────────┐
         ▼                     ▼                     ▼
   Pexels/Pixabay         Cache DB              AssetScraperWorker
   (APIs existentes)   (scraped_assets)         (Playwright, job)
         │                     │                     │
         └─────────────────────┴─────────────────────┘
                               │
                               ▼
                    object storage (R2 / S3 / local)
                    URL pública ponto final para o render
```

### 4.1. *AssetScraperService* (worker)

- **Diretório sugerido:** `workers/asset_scraper/` (novo; simétrico a `stock_video_worker.py` na raiz de `workers/`).
- **Runtime:** processo **Python** com **Playwright** (Chromium headless) ou, em fase 2, worker Node dedicado; o importante é a **fronteira** ser um contrato (task in → `{ mp4_url | storage_path, metadata }` out).
- **Entrada mínima (tarefa):** `source_id` (ex.: `mixkit`), `query` ou `category_slug`, `user_id`/`tenant`, **opcional** `search_url` estável.
- **Saída:** URL pública (GET) de um `.mp4` já no storage do TubeQuant; **nunca** confiar no hotlink de CDN do site como única opção a longo prazo.

### 4.2. *AssetMetadata* / cache

Tabela lógica **`scraped_assets`** (ou nome equivalente; migração futura), por exemplo:

- `id`, `source_id`, `query_normalized`, `source_page_url` (ou fingerprint), `storage_path`, `public_url`, `duration_sec`, `license`, `fetched_at`, `expires_at` (se aplicável).

**Fluxo:** *lookup* antes de Playwright; *insert* após sucesso e upload.

### 4.3. *Scraper provider* (adaptador na API)

- Interface comum com o que o motor de vídeo espera: “dá-me um clip para esta *keyword* e esta duração aproximada”.
- **Implementação:** `ScraperBrollProvider` (nome sugerido) em `apps/api/.../infrastructure/`, a implementar. Orquestrador: estende a **ordem de prioridade** já usada (ex.: Pexels → Pixabay → *cache scraper* → *job assíncrono*).
- Não chamar o browser **dentro** de um *request* HTTP longo: devolver *job_id* e poller / webhook.

### 4.4. *Pré-scraping* (opcional, 2.ª fase)

- *Cron* diário: keywords por nicho (ver **ScriptAdapter** de categorias) → preencher cache.
- Reduz latência na hora do render e aproxima o desenho de “banco B-roll próprio”.

### 4.5. *Blindagem*

- Rotação de `User-Agent`, throttling, **proxy** (se `HTTP_PROXY` / chaves já existir no `.env`).
- *Timeouts* agressivos e *screenshot* on failure (apenas *debug*, não em produção por omissão).

---

## 5. Integração com o “VisualManager” e RunPod (sem overpromising)

- O *VisualManager* no repositório está espalhado (Kit Viral, `generate-from-json`, worker stock). A **ponta de integração** realista é: **a mesma estrutura de `stock_query` / cena** que hoje vira pedido a Pexels, passando também a aceitar *fonte* `scraper:mixkit` quando o plano o permitir.
- O render em RunPod / Celery consome **URL HTTP(s)**; portanto a entrega do scraper é **URL pública** após upload — igual ao resto do pipeline.

---

## 6. O que ainda **não** fazer no mesmo PR (para não quebrar tudo)

- Sítios frágeis (login obrigatório) antes de Mixkit/ páginas muito estáticas.
- Scraping *dentro* de `llm.py` ou do motor C.

---

## 7. Ficheiros / pastas a criar na fase 1 (checklist de implementação)

- [x] `workers/asset_scraper/README.md` + *entrypoint* (`run.py` processando `task.example.json`).
- [x] Contrato de tarefa (`schema` = `asset_scrape_task`, `version` = 1).
- [x] Prova de um **site único** (Mixkit) — *happy path* via listagem + página de item (HTTP; sem Playwright nesta fase no Mixkit).
- [x] Migração `049_scraped_assets` + modelo/repositório SQLAlchemy.
- [x] Endpoints *admin* `GET /api/admin/asset-scraper/lookup` e `POST /api/admin/asset-scraper/scrape` (com OpenAPI no router).
- [x] *Feature flag* de env: `FEATURE_SCRAPER_BROLL` (default: desligado; ver `.env.example`).
- [x] Admin (Vídeo / stock): interruptores **API** e **Scraper**; *checkboxes* por **fonte** de scraper. No banco, `stock_video_providers.scraper_enabled_sources` (lista de IDs, hoje `mixkit`) + `broll_mode` derivado; novos sítios: alinhar com `KNOWN_SCRAPER_SOURCE_IDS` em `stock_video_platform_settings_service.py`.

---

## 8. Prompt (copiar/colar) para o Cursor

Usar com **Agent** ou **Composer** num branch dedicado; anexar este ficheiro e o [`STOCK_VIDEO_PIPELINE.md`](./STOCK_VIDEO_PIPELINE.md).

```text
Lê o repositório TubeQuant e a doc docs/SITES-STOCK-VIDEOS.md e docs/STOCK_VIDEO_PIPELINE.md.

Objetivo: adicionar um “Shadow Asset Scraper” desacoplado, sem quebrar Pexels/Pixabay existentes.

Implementa a FASE 1 mínima:

1) Worker
   - Criar `workers/asset_scraper/` com README, `task.json` de exemplo, e entrypoint (Python) que processa tarefa assíncrona.
   - Usar Playwright (Chromium) headless: receber `source` (ex.: mixkit) + `query`, localizar 1 ficheiro .mp4 visível (elemento <video> src ou network), fazer download para ficheiro temporário, depois fazer upload para o storage já usado pelo projeto (reutilizar padrões de upload existentes) e devolver `public_url` + metadados no output da tarefa.
   - Não fazer Playwright no request síncrono da API: usar job + ficheiro de saída ou tabela de jobs.

2) Banco
   - Migração para tabela `scraped_assets` (campos mínimos: source, query_norm, public_url, storage_path, created_at) com índice para lookup antes de novo scrape.
   - Função “lookup or enqueue” com dedupe por (source, query_norm).

3) API
   - Novo módulo adapter `ScraperBrollProvider` (ou nome alinhado ao `StockBrollProvider`) em `apps/api/`, com interface alinhada ao use case de escolha de B-roll, mas só **ligado** atrás de `FEATURE_SCRAPER_BROLL=1` ou equivalente; default desligado.
   - Não integrar ainda a todos os modos de render: apenas um *happy path* documentado (ex.: enfileirar job a partir de endpoint admin interno).

4) Operação
   - Variáveis de env para proxy, timeout, e user-agent; logging estruturado, sem vazar credenciais.

5) Testes
   - Teste unitário do *normalizador* de query e de dedupe; mock do storage; um teste de *smoke* com Playwright opcional/CI (skip if no env).

6) Respeita o estilo do repo: mudanças focadas, sem refatorações não pedidas, sem editar .env de exemplo com segredos reais.

Se algo estiver ambíguo, escolhe a opção que mantém o pipeline Pexels/Pixabay intacto.
```

---

## 9. Referências internas

- [STOCK_VIDEO_PIPELINE.md](./STOCK_VIDEO_PIPELINE.md) — worker stock actual, FFmpeg.
- [FUNCIONALIDADES_SISTEMA.md](./FUNCIONALIDADES_SISTEMA.md) — mapa do monorepo.
- `apps/api/app/services/stock_video_platform_settings_service.py` — padrão de *providers* no admin.
- Código: `app/services/mixkit_public_scraper.py`, `app/video/infrastructure/scraper_broll_provider.py` (lookup só de cache, por flag).

Quando a FASE 1 estiver estável, convém documentar na UI *admin* qualquer ecrã dedicado (hoje: só API).

### 9.1 Lista de sites (referência rápida, inventário de mercado)

**Sem API pública (ideias de futuras fontes):** Dronestock, Motionplaces, Ineedfx, Mixkit, Vidsplay, Freepik, Monzoom, Footagecrate, Dareful, Pikwizard, entre outros.  
**Com API (já usados noutro fluxo / roadmap):** Coverr, Pexels, Vecteezy, Pixabay, etc.
