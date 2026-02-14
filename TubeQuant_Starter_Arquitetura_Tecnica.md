# TubeQuant — Arquitetura Técnica (Starter AI / Creator Success Engine)

**Documento:** Arquitetura de referência (nível CTO)  
**Projeto:** TubeQuant (TubeHunt Clone evoluído)  
**Módulo novo:** Starter AI / Creator Success Engine  
**Objetivo:** Transformar o SaaS de “monitoramento” em uma plataforma de **orientação para iniciantes**, com recomendações acionáveis de nichos, subnichos e templates de vídeos com alta probabilidade de performance.

---

## 1. Visão Geral do Produto

O TubeQuant já possui uma base forte para profissionais (VPH, outliers, earnings, comparação, scraping híbrido).  
O **Starter AI** adiciona uma camada acima: um **motor de recomendação e execução**.

### Resultado esperado para usuários leigos
O usuário deve conseguir:

1. Escolher um nicho “promissor” baseado em dados reais.
2. Receber subnichos com score de oportunidade.
3. Obter um “modelo de vídeo” (template) pronto: título, estrutura, roteiro, duração, CTA, thumbnail guidance.
4. Ver exemplos reais de canais/vídeos que validam a recomendação.
5. Receber um plano de conteúdo de 7/14/30 dias.
6. Acompanhar evolução e ajustar a estratégia com feedback loop.

---

## 2. Arquitetura Macro (Visão de Alto Nível)

A arquitetura do TubeQuant passa a ter 3 grandes pilares:

1. **Data Layer** (Coleta + histórico)
2. **Intelligence Layer** (Score + recomendações)
3. **Execution Layer** (GUI + planos + templates)

---

## 3. Componentes do Sistema

### 3.1. Apps

```
apps/
  web/  (Next.js 19)
  api/  (FastAPI)
workers/
  scrapers/
  analyzer/
  recommender/        # NOVO
  content_planner/    # NOVO
packages/
  shared-types/
  database/
```

---

## 4. Novos Módulos do Starter AI

### 4.1. Recommender Engine (core)
Responsável por gerar:

- Ranking de nichos
- Ranking de subnichos
- Recomendações de formatos de vídeo
- Templates de roteiro
- Benchmark de canais/vídeos

**Entrada:**
- videos (views, VPH, is_outlier, published_at)
- channels (baseline, sub_count, view_count)
- snapshots (crescimento por período)
- hybrid data (tags, categorias, comentários)
- CPM configs (estimativas financeiras)

**Saída:**
- NicheOpportunityScore
- SubNicheOpportunityScore
- VideoFormatTemplates
- RecommendedVideoBlueprints

---

### 4.2. Content Planner Engine
Gera plano de conteúdo baseado em:

- frequência ideal do nicho
- tipos de vídeos mais performáticos
- sazonalidade (tendências)
- capacidade do usuário (iniciante)

**Saída:**
- calendário 7/14/30 dias
- backlog de ideias priorizadas
- estrutura de vídeos repetíveis

---

### 4.3. Starter AI Assistant (camada UX)
Interface do dashboard para iniciantes:

- Wizard de onboarding
- “Escolha seu objetivo” (renda extra / canal dark / canal pessoal)
- sugestões e recomendações com explicações simples
- “próximo passo” acionável

---

## 5. Novas Tabelas (Banco)

### 5.1. niches
```sql
id BIGSERIAL PK
name TEXT UNIQUE
category TEXT
description TEXT
created_at TIMESTAMP DEFAULT NOW()
```

### 5.2. subniches
```sql
id BIGSERIAL PK
niche_id BIGINT FK
name TEXT
description TEXT
created_at TIMESTAMP DEFAULT NOW()
```

### 5.3. niche_scores
Armazena snapshots do score calculado.

```sql
id BIGSERIAL PK
niche_id BIGINT FK
score FLOAT
competition_score FLOAT
growth_score FLOAT
monetization_score FLOAT
outlier_rate FLOAT
avg_vph FLOAT
calculated_at TIMESTAMP DEFAULT NOW()
```

### 5.4. subniche_scores
```sql
id BIGSERIAL PK
subniche_id BIGINT FK
score FLOAT
competition_score FLOAT
growth_score FLOAT
monetization_score FLOAT
outlier_rate FLOAT
avg_vph FLOAT
calculated_at TIMESTAMP DEFAULT NOW()
```

### 5.5. video_formats
Templates reutilizáveis de vídeos.

```sql
id BIGSERIAL PK
subniche_id BIGINT FK NULL
name TEXT
hook_template TEXT
structure_json JSONB
recommended_duration_seconds INT
thumbnail_rules JSONB
cta_template TEXT
created_at TIMESTAMP DEFAULT NOW()
```

### 5.6. content_plans
```sql
id UUID PK
user_id UUID FK
niche_id BIGINT FK
subniche_id BIGINT FK NULL
period_days INT
plan_json JSONB
created_at TIMESTAMP DEFAULT NOW()
```

### 5.7. user_progress
```sql
id BIGSERIAL PK
user_id UUID FK
plan_id UUID FK
step TEXT
status TEXT
updated_at TIMESTAMP DEFAULT NOW()
```

---

## 6. Scoring Engine (Opportunity Score)

### 6.1. Fórmula principal (exemplo)
O score final deve ser normalizado em 0–100.

```
OpportunityScore =
  (GrowthScore * 0.35) +
  (OutlierRateScore * 0.25) +
  (MonetizationScore * 0.25) +
  (LowCompetitionScore * 0.15)
```

### 6.2. GrowthScore
Baseado em snapshots 7/30/90 dias:

- aumento médio de subs/dia
- aumento médio de views/dia
- regressão linear e R² (já existe no GrowthProjectionService)

### 6.3. OutlierRateScore
Percentual de vídeos marcados como outlier no período:

```
outlier_rate = outliers / total_videos_30d
```

### 6.4. MonetizationScore
Derivado de:

- CPM mapping (já implementado)
- média de views por vídeo
- estimativa de earnings por 1M views

### 6.5. CompetitionScore
Estimativa de competição:

- número de canais relevantes no nicho
- densidade de upload
- dificuldade de ranqueamento (se scraping/tags estiver ativo)

---

## 7. Pipeline de Dados (Workers)

### 7.1. Worker: recommender/run.py (NOVO)
Executa a cada 12h.

**Etapas:**
1. Buscar vídeos novos e outliers recentes
2. Classificar vídeos em nichos/subnichos (por tags/título)
3. Calcular score agregado
4. Persistir niche_scores e subniche_scores
5. Atualizar ranking cacheado

### 7.2. Worker: content_planner/run.py (NOVO)
Executa sob demanda ou 1x/dia.

- Gera planos baseados no perfil do usuário.
- Salva content_plans.

---

## 8. Classificação de Nichos/Subnichos

### 8.1. Estratégia híbrida (sem depender de IA externa)
Inicialmente, evitar LLM para reduzir custo.

#### Métodos:
- keywords dictionary (curated)
- tags extraídas (yt-dlp)
- categorias do YouTube
- TF-IDF simples (scikit-learn)
- clustering leve (KMeans)

### 8.2. Estratégia com LLM (futuro)
Para refinar classificação e gerar templates:

- OpenAI / Anthropic / Gemini
- feature flag ENABLE_LLM_ASSIST

---

## 9. Endpoints REST (API)

### 9.1. Nichos
- `GET /api/starter/niches`
- `GET /api/starter/niches/{id}/subniches`
- `GET /api/starter/niches/{id}/score`

### 9.2. Recomendações
- `GET /api/starter/recommendations?goal=income&country=BR`
- `GET /api/starter/subniches/{id}/formats`
- `GET /api/starter/subniches/{id}/top-outliers`

### 9.3. Planos de Conteúdo
- `POST /api/starter/content-plan`
- `GET /api/starter/content-plan/{id}`
- `PATCH /api/starter/content-plan/{id}/progress`

---

## 10. Frontend (Next.js) — Novas Páginas

### 10.1. Wizard Starter
`/dashboard/starter`

Fluxo:
1. Perguntar objetivo
2. Perguntar país/idioma
3. Perguntar tempo disponível
4. Mostrar nichos recomendados
5. Escolher subnicho
6. Mostrar formatos e exemplos
7. Gerar plano

### 10.2. Página “Niche Explorer”
`/dashboard/niches`

- ranking de nichos
- filtros: país, CPM, crescimento, competição
- gráfico de score

### 10.3. Página “Video Blueprint”
`/dashboard/blueprints/{id}`

- template de vídeo
- roteiro sugerido
- thumbnail guidance
- CTA
- exemplos reais

---

## 11. Diagrama de Arquitetura (Mermaid)

```mermaid
flowchart TD
    subgraph DataLayer["Data Layer"]
        YTAPI["YouTube API"]
        YTDLP["yt-dlp Source"]
        PLAY["Playwright Source"]
        SCRAPER["Worker Scraper"]
        ANALYZER["Worker Analyzer"]
        DB[(Postgres/Timescale)]
    end

    subgraph Intelligence["Intelligence Layer"]
        RECOMMENDER["Worker Recommender (NEW)"]
        PLANNER["Worker Content Planner (NEW)"]
        SCORING["Opportunity Scoring Engine"]
        CLASSIFIER["Niche/Subniche Classifier"]
    end

    subgraph API["FastAPI Layer"]
        REST["Starter API Endpoints"]
        AUTH["JWT Auth"]
        CACHE["Cache Service"]
    end

    subgraph Web["Next.js Layer"]
        DASH["Dashboard"]
        WIZARD["Starter Wizard"]
        NICHES["Niche Explorer"]
        BLUEPRINT["Video Blueprint UI"]
    end

    YTAPI --> SCRAPER
    YTDLP --> SCRAPER
    PLAY --> SCRAPER
    SCRAPER --> DB
    ANALYZER --> DB

    DB --> RECOMMENDER
    DB --> PLANNER

    RECOMMENDER --> CLASSIFIER
    CLASSIFIER --> SCORING
    SCORING --> DB

    PLANNER --> DB

    DB --> REST
    AUTH --> REST
    CACHE --> REST

    REST --> DASH
    REST --> WIZARD
    REST --> NICHES
    REST --> BLUEPRINT
```

---

## 12. Estratégia de Cache

### Cache recomendada
- Redis (se habilitado)
- fallback em memória

### Chaves principais
- `starter:niches:ranking:{country}`
- `starter:subniches:{niche_id}:{country}`
- `starter:formats:{subniche_id}`
- `starter:outliers:{subniche_id}:30d`

TTL recomendado: 6h.

---

## 13. Clean Architecture (Backend)

Estrutura recomendada:

```
apps/api/app/
  domain/
    entities/
    value_objects/
    services/
  application/
    use_cases/
    dto/
  infrastructure/
    repositories/
    data_sources/
    cache/
  api/
    starter.py
```

---

## 14. Observabilidade e Logs

- logs estruturados JSON
- tracing por request_id
- métricas:
  - tempo de execução do worker recommender
  - tempo de classificação
  - custo de scraping

---

## 15. Feature Flags

```bash
ENABLE_STARTER_AI=true
ENABLE_LLM_ASSIST=false
ENABLE_REDIS_CACHE=false
ENABLE_TRENDS_SCRAPING=true
```

---

## 16. Roadmap Técnico (Implementação)

### Fase 1 (MVP Starter AI) — 2 semanas
- tabelas niches/subniches/scores
- worker recommender básico
- endpoints REST
- página /dashboard/niches
- wizard básico

### Fase 2 (Blueprints e Templates) — 2-3 semanas
- video_formats
- templates estruturados
- geração de plano 7/14/30 dias

### Fase 3 (LLM Assist + NLP) — opcional
- integração OpenAI
- geração automática de scripts e títulos
- refinamento de subnichos

### Fase 4 (Feedback Loop)
- medir progresso do usuário
- ajustar recomendações por performance

---

## 17. Benefícios Estratégicos

Este módulo transforma TubeQuant em um produto:

- acessível para iniciantes
- orientado a execução (não só dados)
- mais fácil de vender (promessa clara)
- maior LTV (usuário permanece mais tempo)
- upgrade natural para planos premium

---

## 18. Entregáveis Técnicos

Checklist para o Cursor/Windsurf:

- [ ] Criar migrações Alembic para novas tabelas
- [ ] Criar models SQLAlchemy
- [ ] Criar repositories
- [ ] Criar scoring service
- [ ] Criar recommender worker
- [ ] Criar endpoints starter.py
- [ ] Criar client TS em web/lib/api
- [ ] Criar páginas Next.js (wizard, niches, blueprints)
- [ ] Criar testes unitários + integração
- [ ] Atualizar sidebar + navigation context

---

## 19. Padrões de Teste

### Backend
- pytest
- fixtures com banco em memória (sqlite) ou postgres test container
- testes para:
  - scoring formula
  - repositorios
  - endpoints
  - worker pipeline

### Frontend
- jest + testing library
- testes para wizard flow
- mocks de endpoints starter

---

## 20. Planos de Conteúdo — Visão UX (modo missão, persona leiga)

Objetivo da página: transformar o nicho escolhido em um plano simples do tipo *“Durante 7 dias você posta isso aqui, desse jeito, com esse roteiro e título”*, sem o usuário precisar entender algoritmo, SEO ou copy.

### 20.1 Fluxo da tela

- **Rota:** `/dashboard/content-plans` (ou `/starter-ai/content-plans`).
- Se **não** existir plano ativo / nicho definido → mensagem “Você ainda não escolheu seu nicho” + CTA para o Starter Wizard.
- Se **existir** plano:
  1. **Seleção do tipo:** 7 dias (default) / 30 dias (futuro: 14, 90).
  2. **Plano de 7 dias:**
     - Passo 1 — Formato: Shorts (default) / Longos / Shorts + Longos.
     - Passo 2 — Esforço: 15 min / 30 min / 1 h por dia.
     - Passo 3 — Botão: **Gerar meu plano de 7 dias** → IA gera e persiste o plano.

### 20.2 Resultado na tela (por dia/marco)

Ao **clicar no card do dia ou marco**, deve abrir/expandir o detalhe com as tarefas e conteúdo daquele passo:

- **Dia N (ex.: Dia 1):**
  - Tema (ex.: “Por que X acontece?”)
  - Título sugerido
  - Gancho (hook)
  - Roteiro pronto (blocos)
  - CTA pronto
  - (Opcional) Prompt de thumbnail, tags, duração, horário de postagem
  - Ações: **Marcar como feito**, **Copiar roteiro**, (futuro) Gerar variação, Gerar thumbnail prompt
- **Marco:** título do marco + descrição + mesmo padrão de “expandir ao clicar”.

Modo guiado sugerido (3 blocos):

1. **Próxima ação:** “Hoje você precisa postar o vídeo do Dia 1” + botão **Ver roteiro completo**.
2. **Calendário:** lista dos 7 dias (cards clicáveis para expandir tarefas).
3. **Progresso e motivação:** ex.: “1/7 concluído”, “Se completar 7 dias, você já terá chance de viralizar”.

### 20.3 Backend (geração do plano)

- **Endpoint:** `POST /api/starter/content-plan` (ou futuro `POST /api/starter/content-plan/generate`).
- **Body (exemplo):** `days: 7`, `format: "shorts"`, `effort: "30min"`, `sessionId`/contexto do usuário.
- **Fluxo:** buscar nicho/subnicho do usuário → montar prompt (nicho, país, idioma, formato) → IA retorna JSON com 7 dias → validar → salvar em `content_plans.plan_json` e criar steps de progresso.
- **Estrutura JSON por dia (alvo):** `topic`, `title`, `hook`, `script`, `cta`, `hashtags`, `duration`, `publishing_time`, `thumbnail_prompt`, `retention_tips`. Hoje o plano já pode ter `daily_tasks` e `milestones`; evoluir para incluir esses campos por dia quando a IA gerar roteiro completo.

### 20.4 Gamificação (recomendado)

- Medalha “1º vídeo postado”, streak de dias consecutivos, “faltam X dias para completar seu primeiro ciclo”, mensagens de incentivo.

### 20.5 Modos de plano (recomendação futura)

- **Seguro:** conteúdo fácil e amplo.
- **Viral:** mais agressivo (curiosidade, polêmica, choque).
- **Autoridade:** educativo, longo prazo.

Escolha simples na UI: “Quer crescer rápido ou construir autoridade?”.

---

## 21. Conclusão

O Starter AI é a evolução natural do TubeQuant para o mercado leigo, criando um produto que não só monitora, mas ensina e guia.

O próximo passo ideal é iniciar pela **Fase 1 (MVP Starter AI)** com scoring simples e interface de ranking.

---

## 22. Vídeos em Alta - Implementação Completa ✅

### 22.1. Visão Geral
Módulo adicional implementado para exibir vídeos raspados do YouTube com filtros avançados e layout responsivo.

### 22.2. Features Implementadas

**Backend:**
- Modelo `ScrapedYouTubeVideo` para armazenar vídeos raspados
- Repositório `ScrapedYouTubeRepository` para gestão de dados
- Endpoints REST para listagem e filtros
- Sistema de scraping automatizado

**Frontend:**
- Página `videos-em-alta.tsx` com interface completa
- Layout responsivo de 6 colunas de filtros
- Cards de vídeo com informações detalhadas
- Sistema de busca e ordenação

### 22.3. Layout de Filtros Avançado

**Estrutura de 6 elementos:**
1. **País** - Filtrar por país de origem
2. **Nicho** - Selecionar nicho principal
3. **Subnicho** - Selecionar subnicho (dependente do nicho)
4. **Buscar** - Input para busca por título/canal
5. **Buscar** - Botão de ação (6º elemento)
6. **Ordenar** - Ordenar por recentes/título
7. **Limpar** - Botão integrado na linha

**Lógica implementada:**
- Filtro de subnicho desabilitado até nicho ser selecionado
- Limpeza automática de subnicho ao mudar nicho
- Display de subnicho sem redundância (ex: "Confeitaria" vs "Culinária > Confeitaria")
- Layout responsivo: 2 colunas (mobile) → 3 (tablet) → 6 (desktop)

### 22.4. Correções de Backend

**Problema resolvido:**
- Conflito entre filtros de niche e subniche no mesmo campo `source`
- **Solução:** Implementar lógica `elif` para priorizar subniche sobre niche

**Código corrigido:**
```python
# Se subniche for especificado, usa ele (mais específico)
if subniche and subniche.strip():
    stmt = stmt.where(ScrapedYouTubeVideo.source == subniche.strip())
# Senão, se niche for especificado, usa him
elif niche and niche.strip():
    stmt = stmt.where(ScrapedYouTubeVideo.source == niche.strip())
```

### 22.5. Benefícios da Implementação

- **UX Otimizada:** Filtros intuitivos e responsivos
- **Performance:** Lógica de filtragem eficiente
- **Consistência:** Padrão visual mantido
- **Funcionalidade:** Sistema completo de descoberta de conteúdo

---
