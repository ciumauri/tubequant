# TubeQuant — Plano de Refatoração (Starter + Pro)

Plano de execução incremental para análise e refatoração do TubeQuant, cobrindo os dois perfis de produto:

- **Starter (leigo):** jornada guiada — nichos, subnichos, planos de conteúdo, templates, wizard.
- **Pro (creator):** ferramentas avançadas — dashboard, descoberta, rastreador, ranking, insights, earnings, gerador de conteúdo.

Documento pensado para execução passo a passo via Cursor, com referência à base de código atual (`apps/api`, `apps/web`, `workers/`).

### Responsabilidades por perfil (referência rápida)

| Área | Starter (leigo) | Pro (creator) | Shared |
|------|------------------|---------------|--------|
| **Backend** | Scoring, classifier, planner, recommender, content plans, formats/templates, wizard | Dashboard, discovery, channels, ranking, insights, earnings | Auth, user, config, LLM (hybrid_llm), hybrid_config |
| **Workers** | recommender, content_planner | — | scrapers, analyzer (dados para ambos) |
| **Frontend** | Starter AI, Explorador Nichos, Vídeos em alta, Planos de Conteúdo | Dashboard, Descoberta, Rastreador, Ranking, Banco Títulos, Estatísticas, Insights, Earnings, Gerador Conteúdo | Layout, sidebar, Configurações, Ajuda, Admin (por role) |
| **Plano** | Jornada guiada, templates, progresso | Ferramentas avançadas, analytics, LLM criativo | — |

---

# FASE 0 — Auditoria Estrutural (Diagnóstico)

## 0.1 Mapeamento Starter (leigo)

1. Localizar toda lógica relacionada a:
   - **Scoring:** `apps/api/app/services/starter_service.py` — classe `ScoringEngine` (growth, outlier, monetization, competition → opportunity score).
   - **Classificação de nicho/subnicho:** `apps/api/app/services/niche_classifier.py` — `NicheClassifier` (keywords por nicho/subnicho).
   - **Geração de plano:** `starter_service.generate_content_plan()`, `_generate_plan_days`, `_generate_milestones`; modelos `ContentPlan`, `UserProgress` em `app/models/niche.py`.
   - **Blueprints/templates:** `VideoFormat` em `app/models/niche.py` (hook_template, structure_json, cta_template); uso em `starter_service` ao montar dias do plano.
2. Listar arquivos: `starter_service.py`, `niche_classifier.py`, `cache_service.py`, `app/api/starter.py`, `app/repositories/niche_repository.py`, `app/repositories/video_repository.py`, `app/repositories/user_channel_repository.py`.
3. Workers que usam lógica Starter: `workers/recommender/run.py` (ScoringEngine, repositórios de niche/subniche); `workers/content_planner/run.py` (StarterService, ContentPlanRepository).

## 0.2 Mapeamento Pro (creator)

4. Localizar lógica usada pelo fluxo Pro (sidebar “TubeQuant Pro”):
   - **Dashboard:** `app/api/dashboard.py`, `app/services/` (summary, outliers, scraped-videos, insights, timeline, channel-comparison).
   - **Descoberta de canais:** `app/api/discovery.py` (search, trending, recommendations).
   - **Rastreador / canais:** `app/api/channels.py`, repositórios de canais e vídeos.
   - **Ranking:** `app/services/ranking_service.py` (grade de canal: crescimento, engajamento, consistência).
   - **Explorar nichos:** `app/api/niches.py` (explore).
   - **Earnings:** `app/api/earnings.py`, serviços de estimativa.
   - **Gerador de conteúdo (LLM):** `app/api/llm.py` e `app/api/starter.py` (generate-script, generate-titles, generate-ideas); `app/services/hybrid_llm_service.py` (compartilhado).
5. Identificar onde há checagem de plano (`subscription_plan`): hoje em `app/models/user.py`, `app/api/auth.py`, `app/services/auth_service.py`; **não há** restrição de rota por plano no backend — separação é visual no front (sidebar).
6. Workers que alimentam Pro: `workers/scrapers/`, `workers/analyzer/` (VPH, outlier); dados usados por dashboard, ranking e insights.

## 0.3 Dependências cruzadas e relatório

7. Montar grafo de dependências: endpoints → serviços → repositórios; workers → serviços/repositórios.
8. Identificar: lógica de negócio em controllers; queries SQL em endpoints; cálculos duplicados (ex.: scoring só em `ScoringEngine` vs uso em worker); dependências circulares.
9. Gerar relatório de acoplamento (Starter vs Pro vs compartilhado: auth, LLM, hybrid_config).

**Critério de conclusão:** ✔ Documento com mapa real da arquitetura atual (Starter, Pro e compartilhado).

---

# FASE 1 — Isolamento dos domínios Starter e Pro

## 1.1 Estrutura de módulos

10. Criar sob `apps/api/app/` (ou raiz do backend conforme convenção):
    - **`starter/`** — domínio leigo: domain, application, infrastructure, api.
    - **`pro/`** — domínio creator: domain, application, infrastructure, api.
    - **`shared/`** (ou manter em `core/`) — auth, config, e o que for comum (ex.: cliente LLM, hybrid_config).
11. Subpastas em cada módulo: `domain/`, `application/`, `infrastructure/`, `api/`.

## 1.2 Migrar lógica Starter (leigo)

12. Mover scoring para `starter/domain/services/scoring_service.py` (extrair `ScoringEngine` de `starter_service.py`).
13. Mover planner para `starter/domain/services/planner_service.py` (geração de plano, dias, milestones).
14. Mover recommender para `starter/domain/services/recommender_service.py` (orquestração de rankings de nicho/subnicho e cache).
15. Mover classifier para `starter/domain/services/classifier_service.py` (a partir de `niche_classifier.py`).
16. Mover blueprints/templates para domínio Starter (ex.: `starter/domain/` ou `starter/infrastructure/`) — referência a `VideoFormat` e uso em planos.

## 1.3 Migrar lógica Pro (creator)

17. Agrupar em `pro/`: serviços e use cases de dashboard (summary, outliers, scraped-videos, insights, timeline, channel-comparison), discovery, channels, ranking, earnings.
18. Manter LLM e hybrid_config como **compartilhados** (ou em `shared/`), com APIs Pro e Starter chamando o mesmo núcleo; opcionalmente expor em `pro/application/` e `starter/application/` apenas orquestração por plano.
19. Garantir que rotas Pro (`/api/dashboard/*`, `/api/discovery/*`, etc.) passem a delegar para `pro/api/` e use cases de `pro/application/`.

## 1.4 Pureza de domínio

20. Remover imports de FastAPI nos services de domínio (Starter e Pro).
21. Remover imports diretos de SQLAlchemy nos services de domínio.
22. Garantir que services recebam dados via interfaces (repositórios abstratos ou DTOs).

**Critério de conclusão:** ✔ Services Starter e Pro testáveis isoladamente; fronteira clara entre Starter, Pro e shared.

---

# FASE 2 — Use cases (Starter e Pro)

## 2.1 Use cases Starter (leigo)

23. Criar em `starter/application/use_cases/` (ou equivalente):
    - `get_niche_ranking.py`
    - `generate_content_plan.py`
    - `get_subniche_formats.py`
    - `update_user_progress.py`
    - (opcional) `classify_videos.py` — classificação em batch/single.

## 2.2 Use cases Pro (creator)

24. Criar em `pro/application/use_cases/` (ou equivalente):
    - `get_dashboard_summary.py`
    - `get_channel_ranking.py` (ou equivalente ao ranking atual)
    - `get_insights.py` / `get_timeline.py` / `get_channel_comparison.py`
    - `get_earnings_estimate.py` (ou delegar para serviço de earnings já existente)
    - Use cases de discovery e channels conforme necessário para desacoplar controllers.

## 2.3 Refatorar endpoints

25. Substituir chamadas diretas a services por use cases (tanto em `app/api/starter.py` quanto em dashboard, discovery, channels, etc.).
26. Garantir fluxo: **Endpoint → UseCase → DomainService → Repository** (para Starter e Pro).
27. Remover lógica de negócio dos controllers (deixar apenas orquestração requisição/resposta).

**Critério de conclusão:** ✔ Controllers apenas orquestram; regras de negócio em use cases e domain services.

---

# FASE 3 — Centralização do Scoring Engine (Starter)

## 3.1 Value object e calculator

28. Criar `OpportunityScore` (value object) com: total, growth, outlier, monetization, competition.
29. Criar `OpportunityScoreCalculator` em `starter/domain/` (ou em serviço dedicado), centralizando fórmula e pesos.
30. Remover cálculos duplicados em qualquer outro ponto (incluindo worker recommender).

**Critério de conclusão:** ✔ Alteração de peso feita em um único local; worker e API consomem o mesmo calculator.

---

# FASE 4 — Refatoração dos Workers

## 4.1 Orquestração

31. Garantir que cada worker apenas chame services/use cases (Starter: recommender, content_planner; Pro/dados: scrapers, analyzer).
32. Remover qualquer cálculo direto do worker (ex.: scoring só via `OpportunityScoreCalculator` ou `ScoringService`).

## 4.2 Idempotência e robustez

33. Implementar controle de execução duplicada onde fizer sentido (ex.: recommender, content_planner).
34. Garantir upsert consistente nos repositórios usados pelos workers.
35. Adicionar logs estruturados para execução e erros.

**Critério de conclusão:** ✔ Workers previsíveis e seguros para múltiplas execuções; sem lógica de negócio fora da camada de aplicação/domínio.

---

# FASE 5 — Repositórios e infraestrutura

## 5.1 Padronização

36. Criar/consolidar repositories em `starter/infrastructure/repositories/` e `pro/infrastructure/repositories/` (ou equivalente), mantendo interfaces claras para o domínio.
37. Remover acesso direto ao banco fora dos repositories (em toda a API, incluindo rotas legadas).
38. Garantir que domínio não dependa de detalhes de infra (interfaces no domínio, implementações na infra).

## 5.2 Cache

39. Centralizar acesso ao cache (ex.: Redis) em camada de infra — por exemplo `starter/infrastructure/cache/` e/ou módulo shared; `cache_service` atual usado pelo Starter deve ser movido para infra.
40. Remover chamadas diretas ao cache fora da camada de infra.

**Critério de conclusão:** ✔ Nenhuma query SQL ou acesso a cache fora de repository/camada de infra definida.

---

# FASE 6 — Testes

## 6.1 Unitários

41. **Starter:** testes para scoring (OpportunityScoreCalculator / ScoringService), planner, classifier.
42. **Pro:** testes para serviços de ranking, insights, earnings (conforme escopo definido na Fase 0).

## 6.2 Integração

43. Testar fluxo completo de geração de plano (Starter).
44. Testar endpoint de ranking de nichos (Starter) e de canais (Pro, se aplicável).
45. Testar execução dos workers (recommender, content_planner; opcionalmente scrapers/analyzer).

**Critério de conclusão:** ✔ Cobertura mínima definida (ex.: 80% em `starter/domain` e `starter/application`; meta explícita para Pro); testes de integração cobrindo fluxos críticos.

---

# FASE 7 — Validação final

46. Confirmar que:
    - É possível rodar scoring (Starter) sem banco (com dados injetados).
    - É possível rodar planner (Starter) sem API HTTP.
    - É possível trocar estratégia de scoring sem alterar worker.
    - Feature flag ou plano (LLM / Pro) não impacta domínio principal (Starter continua testável sem LLM).
    - Rotas Pro (dashboard, discovery, ranking, etc.) funcionam via use cases e sem lógica de negócio nos controllers.
    - Frontend continua funcionando com a mesma separação visual Starter vs Pro (sidebar), com backend refatorado por domínio.

**Critério de conclusão:** ✔ Checklist de validação assinado; nenhum regresso nos fluxos leigo e creator.

---

# Resultado esperado

Após conclusão:

- **Starter (leigo)** e **Pro (creator)** são módulos (ou bounded contexts) claramente separados, com domínio, aplicação e infra bem definidos.
- Código desacoplado e escalável; alterações em um perfil não quebram o outro.
- Facilidade para adicionar novas features por perfil (ex.: novos templates Starter; novos relatórios Pro).
- Base sólida para expansão: LLM, novas estratégias de scoring, novos mercados, e evolução independente de Starter e Pro.
- Frontend continua a distinguir Starter e Pro pela experiência (sidebar e fluxos), com backend alinhado a essa separação.

---

# Checklist de conclusão por fase

| Fase | Concluído |
|------|-----------|
| 0 — Auditoria (mapa Starter + Pro + shared, relatório acoplamento) | ✔ Ver `docs/FASE_0_Auditoria_Arquitetura.md` |
| 1 — Isolamento (pastas starter/, pro/, shared; services migrados e puros) | ✔ starter/domain, application, infrastructure; pro/, shared/ |
| 2 — Use cases (Starter e Pro; endpoints só orquestram) | ✔ Starter: 5 use cases; get_niches, recommendations, content-plan, formats, progress |
| 3 — Scoring centralizado (OpportunityScore + Calculator único) | ✔ opportunity_score.py; worker e API usam default_calculator |
| 4 — Workers (só chamam services; idempotência e logs) | ✔ recommender + content_planner: run_lock, log_structured; workers/worker_utils |
| 5 — Repos e cache (sem SQL/cache fora de infra) | ✔ starter/infrastructure/repositories e cache; StarterService usa infra |
| 6 — Testes (unitários + integração; meta de cobertura definida) | ✔ PlannerService, sort_recommendations_by_goal; test_starter_integration (gera plano) |
| 7 — Validação final (checklist de não-regressão assinado) | ✔ Ver `docs/FASE_7_Checklist_Validacao.md` |
