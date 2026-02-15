# 📌 TubeQuant Starter AI — Planos de Conteúdo (7 dias)
## Documento de Especificação Técnica + Fluxo UX (Persona Leiga)

**Versão:** v1.0 (Starter AI Content Plans)

---

## Objetivo

Criar uma funcionalidade que transforme um nicho/subnicho escolhido no Starter AI em um plano de postagem guiado (conteúdo pronto) com:

- Títulos prontos
- Hooks prontos
- Roteiros prontos
- CTA pronto
- Sugestão de duração
- Sugestão de formato (Shorts/Longo)
- Checklist diário (gamificado)

A persona principal é **iniciante absoluto**: foco em simplicidade e execução, não análise.

---

## 1) Visão Geral do Produto (para leigos)

A página "Planos de Conteúdo" deve responder:

**"O que eu posto HOJE para crescer no YouTube?"**

O usuário não deve pensar em estratégia. Ele deve apenas **clicar, copiar e postar**.

---

## 2) Fluxo de Telas (User Journey)

### 2.1 Entrada na Página

**Rota:** `/starter-ai/content-plans` (ou `/dashboard/content-plans`)

Ao abrir, o frontend chama:

- `GET /api/starter/content-plans/status`

O backend verifica:

- se existe uma **starter_session** ativa
- se existe nicho/subnicho definido
- se existe um plano já criado

**Caso A: Usuário não fez Starter AI ainda**

- Tela: "Você ainda não escolheu um nicho. Vamos começar?"
- Botão: **Iniciar Starter AI** → `/starter-ai`

**Caso B: Usuário já tem nicho, mas não tem plano**

- Seleção de plano: **7 dias (recomendado)** / **30 dias (avançado)**
- Seleção de formato: **Shorts** / **Longos** / **Shorts + Longos**
- Seleção de esforço: **15 min/dia** / **30 min/dia** / **1h/dia**
- Botão principal: **🔥 Gerar Plano Agora**

**Caso C: Usuário já tem plano ativo**

- Título: **📌 Seu Plano de Conteúdo (7 dias)**
- Card "Dia Atual"
- Lista Dias 1–7
- Progresso (X/7)
- Botão "Gerar variação" por dia

---

## 3) Fluxo: Clique em "Gerar Plano Agora"

**Frontend envia:**

- `POST /api/starter/content-plans/generate`

**Payload:**

```json
{
  "days": 7,
  "format": "shorts",
  "effort": "30min",
  "mode": "viral"
}
```

**mode (UI para leigos):**

- **Seguro** (mais fácil) → `safe`
- **Viral** (crescer rápido) → `viral`
- **Autoridade** (crescimento sólido) → `authority`

---

## 4) Backend (pipeline)

1. Validar usuário (auth, userId)
2. Buscar dados do Starter AI: tabela **starter_sessions** (selected_niche, selected_subniche, country, language, audience_level, monetization_goal, content_type, channel_style)
3. Construir prompt para IA (JSON, 7 dias, títulos/hooks/roteiros curtos)
4. Chamar IA (Free / BYOK / Pro) com fallback: template → provider secundário → template manual

---

## 5) Estrutura do Roteiro (Shorts)

- **Hook** (0–2s)
- **Problema / Curiosidade** (2–5s)
- **Explicação** (5–20s)
- **Final com CTA** (20–30s)

---

## 6) Output obrigatório (JSON Schema)

```json
{
  "planTitle": "Plano de 7 dias para crescer em História",
  "niche": "História",
  "subniche": "História do Brasil",
  "format": "shorts",
  "days": [
    {
      "day": 1,
      "topic": "A verdade sobre Dom Pedro I",
      "title": "Dom Pedro I fez ISSO e ninguém te contou",
      "hook": "Se você acha que Dom Pedro era herói… você vai se surpreender.",
      "script": [
        "Você sabia que Dom Pedro I quase perdeu o trono por um motivo absurdo?",
        "Ele enfrentava crises internas, pressão de Portugal e revoltas no Brasil.",
        "E o detalhe mais bizarro: ele abriu mão do poder aqui para tentar salvar o reino europeu.",
        "Isso mudou totalmente o rumo da história do Brasil."
      ],
      "cta": "Se você gosta de história real, segue o canal porque aqui tem mais.",
      "hashtags": ["#historia", "#brasil", "#curiosidades"],
      "estimatedDurationSec": 30,
      "bestPostingTime": "19:00",
      "difficulty": "easy",
      "retentionTip": "Use imagens históricas e zoom rápido a cada 2 segundos."
    }
  ]
}
```

- **script**: array de strings (blocos).
- **difficulty**: `easy` | `medium` | `hard`
- **bestPostingTime**: string `HH:mm`

---

## 7) Banco de Dados

### starter_content_plans

- id (UUID), user_id, session_id, days, format, effort, **mode**, status, plan_title, plan_json (JSONB), created_at, updated_at

### starter_content_days (normalizado, para métricas/gamificação)

- id, plan_id, day_number, title, topic, hook, script (JSONB), cta, hashtags (JSONB), estimated_duration_sec, best_posting_time, difficulty, retention_tip, **is_done**, **done_at**, created_at

---

## 8) Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/api/starter/content-plans/status` | hasSession, hasPlan, sessionId, selectedNiche, selectedSubniche |
| POST | `/api/starter/content-plans/generate` | days, format, effort, mode → planId, redirectTo |
| GET | `/api/starter/content-plans/:planId` | plano completo + days[] + progress (done/total) |
| PATCH | `/api/starter/content-plans/:planId/days/:dayNumber/done` | marcar dia concluído → progress |
| POST | `/api/starter/content-plans/:planId/days/:dayNumber/variation` | nova versão título/hook/script/CTA do dia |

---

## 9) UI (comportamento)

- **Bloco A — Dia atual:** título, hook, Copiar Roteiro, Copiar Título, Marcar Feito, Gerar outra versão.
- **Bloco B — Lista 7 dias:** accordion; cada dia: título, status, copiar.
- **Bloco C — Progresso:** barra X/7 + mensagem motivacional.

---

## 10) Gamificação

- 7 dias completos → medalha "Primeiro Ciclo"
- Dias consecutivos → streak
- 2 dias sem postar → "volte hoje"

---

## 11) IA: Free / BYOK / Pro

- **Fase 1 (MVP):** Free = templates; BYOK = OpenAI/Groq.
- **Fallback:** tentar de novo → provider secundário → template manual (usuário nunca vê erro).

---

## 12) Regras de qualidade

- title ≤ 80 caracteres
- hook ≤ 120 caracteres
- script: 4–6 frases curtas
- CTA sempre presente
- hashtags: 3–8

---

## 13) Checklist implementação

**Backend:** status, generate, fetch plan, done day, variation, IA (BYOK + template), fallback.

**Frontend:** tela seleção plano, loading "Gerando plano…", tela plano (Dia Atual + accordion + progresso), botões copiar, gamificação.

---

*Documento de referência para alinhar código e produto.*
