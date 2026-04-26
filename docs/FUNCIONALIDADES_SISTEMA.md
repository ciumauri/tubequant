# Funcionalidades do sistema (visão unificada resumida)

Documento **único** com inventário **resumido** do que o TubeQuant expõe hoje: produto (web), API principal e integrações. Não substitui o código nem o OpenAPI (`/docs`, `/redoc` na API); serve de **mapa rápido**. Detalhes por tema continuam nos ficheiros ligados em [`README.md`](./README.md).

**Última revisão:** 2026-04 (monorepo `apps/web` + `apps/api`).

---

## 1. Autenticação e conta

- Registo, login, sessão, alteração de palavra-passe, export de dados da conta, eliminação de conta (`/api/auth`).
- OAuth Google: URL de autorização e callback (`/api/auth/google`).
- Páginas web: `login`, `cadastro`, callback Google em `app/auth/google/callback`.

---

## 2. Canais YouTube e análise

- CRUD de canais, refresh de dados, jobs de atualização de snapshots, histórico de crescimento, soft-delete e lista de apagados.
- Análise de canal, modelo de canal, estratégia de canal, nota (grade), canais semelhantes, comparação entre canais.
- Rankings de crescimento e listagem de ranking (`/api/channels`).

---

## 3. Dashboard, outliers e dados agregados

- Resumo do dashboard, refresh, outliers (vídeos e títulos), export CSV, tipos de vídeo, insights.
- Vídeos scraped (com filtros; algumas rotas marcadas como deprecated), pesquisa live de vídeos, trending seeds, sugestão de keywords.
- Timeline, comparação de canais (`/api/dashboard`).

---

## 4. Descoberta e nichos (Core + Starter)

- Discovery: pesquisa, trending, análise por canal, nichos e recomendações (`/api/discovery`).
- Exploração de nichos (`/api/niches/explore`).
- **Starter:** nichos, subnichos, formatos, outliers por subnicho, scores, inteligência de nicho/subnicho, RPM benchmark e canais exemplo, recomendações agregadas (`/api/starter` — ver secção 6).

---

## 5. Estimativa de ganhos

- Estimativas globais e por canal, benchmarks, top canais, bulk estimate, comparação entre dois canais (`/api/earnings`).

---

## 6. Starter: lançamento, roadmap e planos

- Roadmap de lançamento (get/patch), checklist de configuração do canal, estado do lançamento (patch e reset).
- **Lançamentos:** lista, criação, edição, arquivo, definir ativo; favoritos de outliers e keywords por lançamento; progresso de validação (alertas, incrementos).
- Ideias de vídeo (gerar, listar, atualizar).
- **Plano de conteúdo:** geração, status, listagem, detalhe por ID, progresso, variação por dia, atualização de dia, geração de ideias/rotes por dia, eliminação de plano.
- **Kit:** rascunhos de kit (`kit-drafts`).
- Classificação de vídeos (batch e por ID), estatísticas do classificador.
- Cache interno do Starter (stats, clear).
- Geração auxiliar de roteiro, títulos e ideias; listagem de configs LLM e uso **no contexto Starter** (endpoints dedicados em `starter`).
- UI: wizard Starter, **Meu Lançamento** (`/dashboard/my-launch`), **Os meus lançamentos** (`/dashboard/my-launches`), nichos, exploração de nichos, planos de conteúdo, Kit viral, gerador de conteúdo, etc. (ver secção 12).

---

## 7. LLM (texto, imagem, thumbnails avançados, CTR, títulos)

- Provedores e configs BYOK: CRUD, ordem, chave, primário, toggle, teste de ligação (`/api/llm`).
- Geração de conteúdo genérica, roteiro, roteiro visual, guia de produção exportável.
- Imagens (sync/async), estado de tarefas; thumbnails (vários modos incl. pivot, async), quota e histórico, extração de texto de thumbnail.
- Previsão de CTR, geração de títulos e ideias, conselheiro CTR, tradução.
- Opções do “script engine” para UI/admin (`script-engine-options`).
- Serviço híbrido de fallback entre provedores (`hybrid_llm_service`).

---

## 8. Thumbnails (rota dedicada)

- Geração via `/api/thumbnails/generate` (camada separada dos fluxos em `/api/llm`).

---

## 9. Áudio / narração (TTS)

- Provedores, configs, credenciais, teste de ligação, narração sync e async, estado de tarefa, download de ficheiro gerado (`/api/audio`).

---

## 10. Música (Suno / kits)

- Prompt de áudio, geração, info de registo, kit de música, listagem e remoção de kits, upload de áudio, remix, ZIP do kit (`/api/music`).
- UI: Music Studio, documentação alinhada em `TUBEQUANT_MUSIC_SUNO_MASTER_STUDIO.md`.

---

## 11. Vídeo e RunPod

- Estratégia de render efetiva, geração a partir de JSON (assíncrona), estado da tarefa, obtenção do vídeo gerado (`/api/video`).
- Webhook RunPod (`/api/webhooks/...`).
- Admin: definições de render de vídeo, integração RunPod (incl. refinaria de roteiro / chaves de plataforma), pipeline de stock B-roll (`/api/admin`); *shadow asset* Mixkit (cache `scraped_assets`, `GET/POST` `/api/admin/asset-scraper/*` com `FEATURE_SCRAPER_BROLL`); ver [SITES-STOCK-VIDEOS.md](./SITES-STOCK-VIDEOS.md).
- UI: explorador de vídeo, admin vídeo; workers em `workers/` (ex.: render RunPod, imagens Cloudflare).

---

## 12. Páginas principais do dashboard (web)

Rotas em `apps/web/app/dashboard/` (cada pasta com `page.tsx`):

| Rota | Função resumida |
|------|------------------|
| `/dashboard` | Home do dashboard |
| `/dashboard/my-launch` | Trilha Meu Lançamento (roadmap + execução) |
| `/dashboard/my-launches` | Gestão de vários lançamentos |
| `/dashboard/starter-wizard` | Wizard Starter |
| `/dashboard/niches`, `/dashboard/explore-niches` | Nichos e exploração |
| `/dashboard/content-plans` | Planos de conteúdo |
| `/dashboard/kit-viral` | Kit viral |
| `/dashboard/content-generator` | Geração de conteúdo |
| `/dashboard/channel-discovery` | Descoberta (dashboard) |
| `/discovery` | Descoberta (página dedicada) |
| `/dashboard/channel-stats`, `/dashboard/channel/[id]` | Estatísticas e detalhe de canal |
| `/dashboard/channel-tracker`, `/dashboard/ranking` | Acompanhamento e ranking |
| `/dashboard/insights` | Insights |
| `/dashboard/keyword-analyzer` | Palavras-chave |
| `/dashboard/title-bank` | Banco de títulos |
| `/dashboard/earnings-estimator` | Estimativa de ganhos |
| `/dashboard/video-explorer` | Explorador de vídeo |
| `/dashboard/music-studio` | Estúdio de música |
| `/dashboard/seo-extractor` | Extrator SEO |
| `/dashboard/hybrid-data-config` | Config híbrida de dados |
| `/dashboard/settings` | Definições (incl. LLM/BYOK conforme UI) |
| `/dashboard/billing` | Faturação Stripe |
| `/dashboard/help` | Ajuda |
| `/dashboard/admin-users`, `/dashboard/admin-modules`, `/dashboard/admin-scrapers`, `/dashboard/admin-video` | Área admin |

Landing pública: `app/(landing)/page.tsx`. Descoberta pública: `/discovery`.

---

## 13. SEO e roteiros determinísticos

- **SEO extractor** (`/api/v1/seo`): extração, listagem de resultados, health.
- **Scripts v1** (`/api/v1/scripts`): ingestão de outlier, listagem de padrões, health, geração pública de roteiro estilo outlier.
- **Modelagem de roteiro** (`/api/script-modeling`): espelhamento / mirror modeling.

---

## 14. Configuração híbrida de dados

- Ler e gravar config híbrida, testar fontes, estado (`/api/hybrid-config`).

---

## 15. Faturação (Stripe)

- Checkout session e webhook (`/api/billing`).

---

## 16. Módulos da sidebar e administração

- Sidebar por utilizador: leitura das chaves visíveis (`/api/sidebar-modules`); admin altera mapa global (`/api/admin/sidebar-modules`).
- Admin: listar utilizadores, plano, apagar utilizador; definições de vídeo e RunPod (secção 11).
- **Scrapers (admin):** estado, histórico de runs, intervalo, toggle, run agora (`/api/admin/scrapers`).

---

## 17. Infraestrutura, cache e saúde

- Proxy (status, test, refresh), TimescaleDB (status, setup, tendências por canal, performance por vídeo), health agregado (`/api/infrastructure`).
- Cache: estatísticas, cleanup, refresh por canal (`/api/cache`).
- Health da app: `/health`, `/api/health`.

---

## 18. Workers e repositório

- **API:** `apps/api` (FastAPI).
- **Frontend:** `apps/web` (Next.js).
- **Base de dados compartilhada:** `packages/database`.
- **Workers:** `workers/` (scrapers, analyzer, RunPod vídeo, Cloudflare image, etc.) — cada um com o seu `README` onde existir.

---

## Como manter este documento

- Ao adicionar **rota pública de produto** ou **prefixo novo na API**, atualiza a secção correspondente (ou cria uma linha na tabela da secção 12).
- Para profundidade técnica, prefere **um** doc canónico por tema e liga a partir de [`README.md`](./README.md).
