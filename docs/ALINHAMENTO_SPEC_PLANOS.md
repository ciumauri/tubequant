# Alinhamento: Spec Planos 7 dias vs implementação atual

Referência: `SPEC_PLANOS_CONTEUDO_7DIAS.md`  
Objetivo: mapear o que já existe e o que falta para bater 100% com a spec.

---

## Rotas e entrypoint

| Spec | Atual | Ação |
|------|--------|------|
| `/starter-ai/content-plans` | `/dashboard/content-plans` | Ok manter dashboard; spec pode usar mesmo componente |
| GET `content-plans/status` antes de decidir Caso A/B/C | Não existe | **Criar** `GET /api/starter/content-plan/status` (ou content-plans/status) |

---

## Casos de entrada (A/B/C)

| Spec | Atual | Ação |
|------|--------|------|
| Caso A: sem nicho → "Você ainda não escolheu..." + Ir Starter AI | Estado vazio com texto similar + "Ir para Starter AI" | Ok |
| Caso B: tem nicho, sem plano → 7/30 dias, formato, esforço, Gerar | "Novo plano rápido" (7/30, Shorts/Longos/Mixed, 15/30/60 min) quando já tem plano | Falta: **status** para mostrar Caso B quando tem sessão e 0 planos; hoje só mostramos "Novo plano rápido" quando já existe ≥1 plano |
| Caso C: tem plano → Card Dia Atual + lista 7 dias + progresso | Lista de planos + ao selecionar: passos Dia 1–7, expandir com título/roteiro, marcar concluído | Falta: **card "Dia Atual"** em destaque; **script como array** no JSON; **Gerar variação** por dia |

---

## Geração de plano

| Spec | Atual | Ação |
|------|--------|------|
| POST `content-plans/generate` body: days, format, effort, **mode** | POST `content-plan` body: niche_id, subniche_id, period_days, format, effort | Adicionar **mode** (safe/viral/authority) no request e no backend; paths diferentes (content-plans vs content-plan) podem coexistir ou unificar |
| Backend usa **starter_sessions** | Backend usa niche_id/subniche_id do body (sem tabela sessions) | Spec assume sessão; hoje não temos `starter_sessions` — ou **criar** tabela e status, ou manter "último plano" para quick create |
| IA com fallback (template → retry → template) | Template fixo por nicho em `_generate_plan_days` | Ok para MVP; depois: BYOK + fallback |

---

## Schema do plano (JSON)

| Spec | Atual | Ação |
|------|--------|------|
| `script` = **array** de strings | `script` = string única (blocos com \n) | **Backend:** gerar `script` como array; **Frontend:** aceitar array ou string |
| `estimatedDurationSec` (número) | `duration` (string ex. "45-60s") | Opcional: adicionar estimatedDurationSec e manter duration legível |
| `bestPostingTime` "HH:mm" | `publishing_time` (ex. "19h") | Normalizar para "HH:mm" se quiser 100% spec |
| `difficulty` easy/medium/hard | Não no dia | Adicionar no `_generate_plan_days` por dia |
| `retentionTip` (singular) | `retention_tips` (array) | Spec usa 1 por dia; podemos manter array com 1 item ou trocar para retentionTip |

---

## Banco de dados

| Spec | Atual | Ação |
|------|--------|------|
| **starter_content_plans** (session_id, mode, status, plan_title) | **content_plans** (sem session_id, mode, status; plan_json tem título) | Migração opcional: adicionar session_id, mode, status, plan_title; ou seguir com content_plans e plan_json |
| **starter_content_days** (tabela normalizada, is_done, done_at) | **user_progress** (step = day_1..day_N, status) + dias dentro de plan_json | Spec permite métricas por dia; hoje progresso está em user_progress. Para 100% spec: **criar** starter_content_days e preencher ao gerar; marcar is_done via PATCH days/:dayNumber/done |

---

## Endpoints

| Spec | Atual | Ação |
|------|--------|------|
| GET `content-plans/status` | — | **Criar** |
| POST `content-plans/generate` | POST `content-plan` | Unificar path ou criar alias com mode |
| GET `content-plans/:planId` | GET `content-plan/:id` | Ok; resposta pode incluir days[] + progress (done/total) no formato spec |
| PATCH `content-plans/:planId/days/:dayNumber/done` | PATCH `content-plan/:id/progress` (step, status) | Alias ou novo endpoint que traduz dayNumber → step day_N |
| POST `content-plans/:planId/days/:dayNumber/variation` | — | **Criar** (gerar nova versão do dia; pode ser template ou IA depois) |

---

## UI (blocos)

| Spec | Atual | Ação |
|------|--------|------|
| **Bloco A — Dia atual** (card principal: título, hook, Copiar Roteiro, Copiar Título, Marcar Feito, Gerar outra versão) | Detalhe do plano com lista de passos; ao expandir dia: título, hook, roteiro, CTA, Copiar roteiro | **Adicionar** card em destaque "Dia X — Poste isso hoje" no topo do detalhe (dia atual = primeiro não feito); botões Copiar Título e **Gerar variação** |
| **Bloco B — Accordion 7 dias** | Lista de passos (Dia 1–7) expandível | Ok; já temos |
| **Bloco C — Progresso** (X/7 + mensagem motivacional) | Barra de progresso + "X de Y passos" | Adicionar **mensagem motivacional** conforme spec (ex.: "Falta pouco para entrar no ritmo...") |

---

## Gamificação

| Spec | Atual | Ação |
|------|--------|------|
| Medalha "Primeiro Ciclo" (7 dias) | — | **Criar** (badge ou toast ao completar 7/7) |
| Streak dias consecutivos | — | **Criar** (lógica + exibição) |
| "Volte hoje" após 2 dias sem postar | — | **Criar** (opcional) |

---

## Priorização sugerida (MVP → spec)

1. **Alta:** GET status (para Caso A/B/C); modo **mode** (safe/viral/authority) no generate; **script** como array no JSON.
2. **Alta:** Card **"Dia Atual"** no topo + botão **Copiar Título** + endpoint **Gerar variação** (pode retornar template no início).
3. **Média:** Mensagem motivacional no progresso; normalizar bestPostingTime/difficulty/retentionTip no JSON.
4. **Baixa:** Tabela starter_content_days; starter_sessions; gamificação (medalha, streak); BYOK/IA real.

Salvei a spec em `docs/SPEC_PLANOS_CONTEUDO_7DIAS.md` e este alinhamento em `docs/ALINHAMENTO_SPEC_PLANOS.md`. Quer que eu implemente algum desses itens em seguida (por exemplo: endpoint status + mode + script como array + card "Dia Atual" + botão "Gerar variação")?
