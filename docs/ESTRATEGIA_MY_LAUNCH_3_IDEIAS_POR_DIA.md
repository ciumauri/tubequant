# Estratégia: Meu Lançamento — 3 ideias/dia, retenção por desbloqueio

## Objetivo
- Gerar **3 ideias** (e depois **3 roteiros**) **por dia**, apenas para o dia desbloqueado.
- **Bloquear** os dias seguintes: o próximo dia só libera quando o usuário **marcar o dia anterior como concluído** (retenção).

## Comportamento atual (referência)
- **Dia 8**: botão "Gerar 30 ideias" chama `generateContentPlan()` e gera um plano inteiro com templates (sem IA).
- **Dias 9–18**: já vêm com bloqueio em sequência — uma tarefa só desbloqueia quando **todas as anteriores** estão concluídas (`get_launch_roadmap.py`: `prev_all_done`).
- Cada dia exibe 1 roteiro (template); não há geração por dia.

## Comportamento desejado

### Configuração do Canal (Dias 4–8)
- **Dia 8** é o último dia da fase "Configuração do Canal" (tarefa "Revisar configurações").
- Não existe mais a fase "Iniciar fase de gravação"; o plano é criado quando o usuário clica em **"Criar meu plano"** no topo da fase "Seus primeiros 30 vídeos" (visível quando Dias 1–8 estão concluídos e ainda não há plano).

### Dias 9–18 (cada dia)
- Dia permanece **bloqueado** até o dia anterior estar **concluído** (comportamento atual mantido).
- Quando o dia está **desbloqueado**:
  1. **"Gerar 3 ideias"** → chama `/api/llm/generate-ideas` com `count: 3` (e nicho/subnicho do usuário). Persiste as 3 ideias **só para esse dia** (ex.: `plan_json` com estrutura por dia).
  2. Exibir as **3 ideias** naquele card do dia.
  3. **"Gerar 3 roteiros"** (ou "Gerar roteiros do dia") → para cada uma das 3 ideias, chama `/api/llm/generate-script` (ou endpoint em batch). Persiste os 3 roteiros (título, hook, script) **só para esse dia**.
  4. Exibir os **3 roteiros** no card (3 blocos: título, hook, roteiro).
  5. Botão **"Marcar dia como concluído"** / **"Marcar como postado"** → marca a tarefa desse dia como `completed` → **próximo dia desbloqueia**.

### Retenção
- Não é possível ver nem gerar conteúdo do Dia 10 sem ter concluído o Dia 9; idem para 11, 12, … 18.
- Objetivo: usuário voltar à plataforma dia a dia para gerar e marcar conclusão.

## Persistência

- **Plano** (`content_plan.plan_json`):
  - Criado ao clicar **"Criar meu plano"** (quando Dias 1–8 estão concluídos), sem preencher dias com IA.
  - Estrutura dos 10 dias de gravação (9–18):
    - `days`: array de 10 itens, índice `i` = dia de produção `i+1` (Dia 9 = índice 0, Dia 18 = índice 9).
    - Cada item: `{ "day": 9|10|...|18, "ideas": [...], "videos": [{ "title", "hook", "script" }, ... ] }`.
  - Ao "Gerar 3 ideias" do Dia N: preencher `days[i].ideas` para o dia correspondente.
  - Ao "Gerar 3 roteiros" do Dia N: preencher `days[i].videos` com os 3 roteiros.

- **Progresso** (`user_launch_progress`):
  - Continua como hoje: `day_9_video`, `day_10_video`, … `day_18_video` com status `pending` / `completed`.
  - Marcar dia como concluído = atualizar essa tarefa para `completed` (já existe).

## APIs

- **Ideias**: `POST /api/llm/generate-ideas` com `count: 3`. Hoje o schema permite até 10; 3 está dentro do limite.
- **Script**: `POST /api/llm/generate-script` por vídeo (3 chamadas por dia), ou novo endpoint de batch no backend, ex.: `POST /api/starter/content-plan/{plan_id}/days/{day_number}/generate-scripts` que recebe as 3 ideias (ou lê do plan_json), gera 3 scripts e atualiza o plano.

## Resumo

| Onde        | Ação |
|------------|------|
| Dias 4–8   | Configuração do Canal (5 dias); Dia 8 = "Revisar configurações". |
| Fase 9–18  | Se ainda não tem plano: card "Criar meu plano" no topo. Depois: por dia, Gerar 3 ideias → Gerar 3 roteiros → Marcar como postado → próximo dia desbloqueia. |
| Bloqueio   | Mantido: dia N só desbloqueia quando dia N−1 está concluído (retenção). |
