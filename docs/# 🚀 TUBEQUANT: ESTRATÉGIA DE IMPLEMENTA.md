# 🚀 TUBEQUANT: ESTRATÉGIA DE IMPLEMENTAÇÃO STARTER AI (V2)

Este documento consolida a inteligência extraída do curso de YouTube e define a arquitetura de implementação para transformar o TubeQuant em uma ferramenta de execução para iniciantes.

---

## 1. DATA LAYER (BASE DE CONHECIMENTO)

**Regra:** Nenhum dado de nicho ou RPM deve ser 'hardcoded' no frontend. Tudo deve ser servido via API.

### 1.1 Tabela: `niches` (Enriquecimento)

Adicionar via migração Alembic:

- `rpm_benchmark` (Float): Valor médio de RPM extraído do curso.
- `example_channels` (JSONB): Lista de objetos `[{ "name": "...", "url": "..." }]`.
- `optimization_rules` (JSONB): Checklists específicos para o nicho.

### 1.2 Seed de Dados (Curso)

Canais de referência e RPMs típicos devem ser populados no banco:

- **Exemplo Tech:** RPM ~$8.00 | Canais: TechCrunch, Marques Brownlee.
- **Exemplo Finanças:** RPM ~$15.00 | Canais: Graham Stephan, Bruno Perini.

---

## 2. INTELLIGENCE LAYER (WIZARD REFATORADO)

O Wizard deve ser um fluxo de "Revelação Progressiva". Não sobrecarregue o usuário com texto.

### Passo 6: Modelo de Vídeo (Otimizado)

- **Cards Dinâmicos:** Exibir RPM e Canais de Referência buscados diretamente do banco pelo `niche_id`.
- **Seleção de Duração:** Botões claros para 7, 14 ou 30 dias.
- **Checklist de Vídeo (Oculto):** Remover o texto estático da tela. Usar um componente `Drawer` ou `Modal` chamado "Ver Guia de Otimização" que contém:
  - Checklist de Título (3 referências, palavras-chave).
  - Checklist de Tags e Descrição.
  - Estrutura de Endscreens.

---

## 3. EXECUTION LAYER (JORNADA DE 21 DIAS)

O "Plano de 21 dias" do curso não é um documento de ajuda, é o **Onboarding do Produto**.

### 3.1 Aba: "Meu Lançamento" (Dashboard)

Substituir o checklist estático da página de ajuda por um **Roadmap Interativo** na Home do usuário Starter:

- **Fase 1: Fundação (Dias 1-4)**
  - [ ] Criar conta e Canal
  - [ ] Arte e Banner (Links para templates Canva)
  - [ ] Verificação por telefone
- **Fase 2: Estratégia (Dias 5-11)**
  - [ ] Definição de 30 ideias (baseadas nos Outliers do sistema)
  - [ ] Configuração de palavras-chave do canal
- **Fase 3: Execução (Dias 12-21)**
  - [ ] Produção em lote (Batching)
  - [ ] Primeiro Upload Privado
  - [ ] Otimização SEO (Título/Tags)

---

## 4. PADRÕES TÉCNICOS DE IMPLEMENTAÇÃO

### 4.1 Backend (FastAPI)

- **Endpoint:** `GET /api/starter/niche-intelligence/{niche_id}`
- **Responsabilidade:** Retornar RPM, Canais e Checklists específicos.
- **Service:** `NicheService` deve centralizar a lógica de fallback (se não houver dado específico, retornar média da categoria).

### 4.2 Frontend (React 19 + Tailwind v4)

- **Componentes:** Usar `@base-ui/react` para Modais e Progress Bars.
- **Identificação:** Aplicar `data-slot` em todos os novos componentes de card e lista.
- **UX:** Ao finalizar o Wizard, o redirecionamento deve ser para `dashboard/my-launch` (O Roadmap de 21 dias).

---

## 5. CHECKLIST DE LIMPEZA (PARA O CURSOR)

1. [ ] **Remover** JSONs de dentro de `app/data/` após a migração para o banco.
2. [ ] **Remover** o checklist de configuração de canal da página `/dashboard/ajuda`.
3. [ ] **Substituir** botões de 7/14/30 dias mocados por uma lógica de `PlanGeneratorService` no backend.
4. [ ] **Refatorar** `starter-wizard.tsx` para usar o Design System (variáveis CSS de superfície e foreground).

# 🚀 TUBEQUANT: REFATORAÇÃO DO MÓDULO STARTER AI (V2)

Este documento define a estratégia para remover dados mocados e integrar o conhecimento do curso (RPM, Nichos e Roadmap de 21 dias) de forma profissional na arquitetura do sistema.

---

## 1. DATA ARCHITECTURE (BACKEND)

**Objetivo:** Centralizar a inteligência no PostgreSQL para que a UI apenas consuma via API.

### 1.1 Migração de Dados (Alembic)

Mover dados dos arquivos JSON para a tabela `niches` ou uma nova tabela de referência:

- **Campos novos em `niches`:**
  - `rpm_benchmark`: Float (ex: 12.50)
  - `example_channels`: JSONB (ex: `[{"name": "Tech Channel", "url": "..."}]`)
  - `roadmap_21_days`: JSONB (Estrutura de passos e tarefas)

### 1.2 Endpoints (FastAPI)

- `GET /api/starter/niche-intelligence/{niche_id}`: Retorna o "pacote" de dados do nicho para o Wizard.
- `GET /api/starter/launch-roadmap`: Retorna o estado atual do progresso de 21 dias do utilizador logado.

---

## 2. REESTRUTURAÇÃO DA UI (WIZARD & DASHBOARD)

### 2.1 Wizard Passo 6: "O Guia do Nicho"

O passo 6 deve ser um painel de dados dinâmico, não uma página de texto.

- **Componentes:**
  - `RPMBadge`: Mostra o RPM vindo da API com tooltip explicativa.
  - `ExampleChannelsList`: Links externos para os canais de referência.
  - `OptimizationTrigger`: Um botão que abre um **Drawer lateral** com o Checklist de Vídeo (Título, Tags, Descrição). _Não mostrar este texto diretamente na tela do wizard._

### 2.2 Aba "Meu Lançamento" (A Grande Mudança)

**Ação:** Remover o checklist de configuração de canal da página de `/ajuda`.
**Novo Destino:** `/dashboard/my-launch`
Este será o "Centro de Comando" do utilizador Starter:

- **Visual:** Um Stepper (Linha do Tempo) dividido em 3 fases:
  1. **Fase 1 (Dias 1-4):** Configuração Técnica (Checklist de conta, banner, verificação).
  2. **Fase 2 (Dias 5-15):** Estratégia de Conteúdo (Geração do plano de 7/30 dias).
  3. **Fase 3 (Dias 16-21):** Publicação e Otimização (Checklist de SEO).

---

## 3. CHECKLIST DE EXECUÇÃO PARA O CURSOR

Use o seguinte prompt para orientar a IA:

> "Cursor, vamos refatorar o Starter AI. Siga estas ordens técnicas:
>
> 1. **Data:** Mova os dados de RPM e Canais dos arquivos JSON para o banco de dados. Delete os JSONs após a migração.
> 2. **Backend:** O serviço `NicheService` deve prover os dados para o Wizard via API.
> 3. **UI Clean-up:** No ficheiro `starter-wizard.tsx`, limpe o passo 6. Use cards pequenos para RPM e Canais. O checklist de vídeo deve ser movido para um componente `Drawer`.
> 4. **New Feature:** Crie a página `dashboard/my-launch` com o Roadmap de 21 dias interativo (Stepper). Remova a lista de ajuda estática da página `/ajuda`.
> 5. **Design:** Use apenas cores do Tailwind v4 (`bg-surface`, `text-foreground`). Garanta que o progresso do roadmap seja salvo no banco para o utilizador não perder o estado."

---

## 4. ESTRUTURA DO ROADMAP DE 21 DIAS (JSON)

```json
{
  "fase_1": {
    "titulo": "Fundação",
    "tarefas": [
      { "id": 1, "label": "Criar Conta Google", "status": "pending" },
      { "id": 2, "label": "Configurar Banner e Logo", "status": "pending" },
      { "id": 3, "label": "Verificação por Telefone", "status": "pending" }
    ]
  },
  "fase_2": {
    "titulo": "Conteúdo",
    "tarefas": [
      { "id": 4, "label": "Gerar 30 ideias de vídeos", "status": "pending" },
      { "id": 5, "label": "Definir Palavras-Chave do Canal", "status": "pending" }
    ]
  }
}
```
