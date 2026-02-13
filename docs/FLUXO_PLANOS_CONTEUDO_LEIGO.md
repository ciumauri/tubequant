# Onde está o fluxo “leigo” (Planos de Conteúdo)

Fluxo desejado:
1. Entra em Planos de Conteúdo  
2. Escolhe 7 dias  
3. Escolhe Shorts  
4. Escolhe tempo diário  
5. Clica “Gerar”  
6. Recebe 7 vídeos prontos (título + roteiro)  
7. Marca concluído cada dia  

---

## Onde está hoje (implementação atual)

| Passo | Onde está | Arquivo / trecho |
|-------|-----------|-------------------|
| **1. Entra em Planos de Conteúdo** | Sidebar → “Planos de Conteúdo” → página lista de planos | `apps/web/components/dashboard/sidebar.tsx` (item `content-plans`) → `apps/web/components/dashboard/content-plans.tsx` (título “Planos de Conteúdo” ~linha 302) |
| **2. Escolhe 7 dias** | **Não existe escolha visível.** O plano é sempre gerado com 7 dias (default no backend e no wizard). | `apps/api/app/services/starter_service.py` (`period_days` no request, default 7); wizard envia `period_days: 7` fixo |
| **3. Escolhe Shorts** | **Não existe escolha visível.** Formato é fixo “shorts” na chamada da API. | `apps/web/components/dashboard/starter-wizard.tsx` (~linha 196: `format: 'shorts'`) |
| **4. Escolhe tempo diário** | Wizard, passo 2 “Tempo Disponível”: 1–5h / 6–15h / 16+h por semana. | `starter-wizard.tsx`: `timeOptions` (~96), step 2 (~linhas 230+), e `effort` no `generateContentPlan` (~198) |
| **5. Clica “Gerar”** | Wizard, depois de escolher nicho/subnicho e formatos (passos 4–6). Botão que chama `createContentPlan` e gera o plano. | `starter-wizard.tsx`: `createContentPlan` (~187), botão “Gerar” no step 6 (~linha 500+) |
| **6. Recebe 7 vídeos (título + roteiro)** | Backend monta `plan_json.days[]` com topic, title, hook, script, CTA, etc. Na tela: lista de planos → clica num plano → expande “Dia N” e vê título/roteiro. | Backend: `starter_service.py` `_generate_plan_days`; front: `content-plans.tsx` (card expandido com `dayInfo`: topic, title, hook, script, CTA, “Copiar roteiro”) |
| **7. Marca concluído cada dia** | Na página Planos de Conteúdo: seleciona um plano → lista “Dia 1”, “Dia 2”, etc. → botão (check) para marcar concluído. | `content-plans.tsx`: `handleProgressUpdate`, steps com `Button` check (~454+) e PATCH progress na API |

---

## Problema

- O usuário **entra em Planos de Conteúdo**, mas **“escolhe 7 dias”**, **“escolhe Shorts”** e **“escolhe tempo”** + **“Gerar”** estão no **Starter Wizard** (outra página).  
- Para criar plano ele precisa: Planos de Conteúdo → “Novo Plano” / “Criar Plano com IA” → **ir para o Wizard** (objetivo, tempo, país, nicho, subnicho, formatos) → Gerar.  
- Ou seja: **não está implementado “tudo em Planos de Conteúdo”**; 7 dias e Shorts nem são escolhas visíveis (são padrão).

---

## Implementação do fluxo “sem precisar saber nada” (em Planos de Conteúdo)

- **Quando não tem plano:** mensagem “Você ainda não escolheu seu nicho” + botão **“Ir para Starter AI”** (`content-plans.tsx` estado vazio).
- **Quando já tem pelo menos um plano:** ao clicar **“Novo Plano”** abre o bloco **“Novo plano rápido”** na mesma página com:
  - **Quantos dias?** 7 dias / 30 dias  
  - **Qual tipo de conteúdo?** Shorts (mais fácil) / Vídeos longos / Shorts + Longos  
  - **Quanto tempo por dia?** 15 min / 30 min / 1 hora  
  - Botão: **“Gerar meu plano de X dias”**  
- O backend usa o **nicho do primeiro plano** existente; o texto avisa: “Usando o mesmo nicho do seu último plano. Para trocar de nicho, use Starter AI no menu.”
- Após gerar: lista atualiza, o novo plano é selecionado e o usuário vê os dias; ao clicar em cada dia, vê título + roteiro e pode marcar concluído.

Assim, **entra em Planos de Conteúdo → (primeira vez) Ir para Starter AI → (depois) Novo Plano → escolhe 7 dias, Shorts, tempo → Gerar → recebe 7 vídeos → marca concluído** está implementado.
