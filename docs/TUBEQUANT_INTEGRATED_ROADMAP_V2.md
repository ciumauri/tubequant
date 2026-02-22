# 📑 TUBEQUANT: ROADMAP INTEGRADO & MOTOR DE EXECUÇÃO (V2)

## 1. VISÃO GERAL: O FLUXO UNIFICADO
O usuário não alterna entre "Roadmap" e "Planos". Ele vive dentro de uma **Trilha de Lançamento de 21 Dias**.
- **Dias 01-11 (A Fundação):** Tarefas de configuração, estratégia e validação de nicho.
- **Dias 12-21 (A Operação):** Cada dia do Roadmap é, na verdade, um **Vídeo do Plano de Conteúdo** para ser produzido e postado.

---

## 2. ESTRUTURA DAS FASES (LÓGICA DE NEGÓCIO)

### 🟢 FASE 1: FUNDAÇÃO (DIAS 01-07)
*Bloqueia a geração de conteúdo até que o canal esteja pronto.*
- **Ação Principal:** Checklist Interativo (15 itens do curso).
- **Integração:** No passo de "Nicho", carregar automaticamente `rpm_benchmark` e `example_channels` da tabela `niches`.

### 🟡 FASE 2: ESTRATÉGIA (DIAS 08-11)
*O usuário precisa "alimentar" o sistema para ter um plano bom.*
- **Tarefa Crítica (Dia 09):** O Roadmap abre o módulo de **Descoberta**. O usuário DEVE favoritar 3 vídeos outliers.
- **Gatilho de IA (Dia 11):** Botão "Gerar Meu Plano de Vídeos".
    - **Input:** Nicho + 3 Outliers Favoritados.
    - **Output:** Criação automática de um registro na tabela `content_plans` vinculado ao Roadmap do usuário.

### 🔴 FASE 3: EXECUÇÃO (DIAS 12-21)
*Aqui o Roadmap vira o Gerenciador de Postagens.*
- **Visual:** O card do Roadmap para os dias 12 a 21 se expande e exibe o conteúdo do Plano de Conteúdo gerado:
    - **Título, Hook e Roteiro.**
    - **Checklist de Otimização de Vídeo** (Título, Tags, Descrição, Endscreens).
    - **Status de Postagem:** Botão "Marcar como Postado" que atualiza o progresso do Roadmap.

---

## 3. ESPECIFICAÇÃO TÉCNICA PARA O CURSOR

### 3.1 Modelagem de Dados Integrada
A tabela de progresso do usuário deve vincular as duas pontas:
```json
// user_launch_state
{
  "user_id": "uuid",
  "current_day": 12,
  "status": "active",
  "content_plan_id": "uuid_gerado_no_dia_11",
  "completed_tasks": [1, 2, 3, 4...]
}
```

### 3.2 Lógica de Interface (UI)
- **Rota Única:** `/dashboard/my-launch`.
- **Componente RoadmapCard:** Deve ser dinâmico.
    - **if (day < 12):** Renderiza TaskChecklist (estático/configuração).
    - **if (day >= 12):** Renderiza VideoExecutionCard (dinâmico, buscando dados do content_plan_id).

---

## 4. PROMPT DE IMPLEMENTAÇÃO
- **Fim dos Mocks:** Crie uma migração para a tabela niches incluindo rpm_benchmark, example_channels e roadmap_tasks (JSONB). Popule com os dados do curso.
- **Fluxo de Bloqueio:** O usuário não pode acessar os passos do Dia 12 sem completar o 'Gatilho de Geração' do Dia 11.
- **Integração de Dados:** No Dia 11, ao clicar em 'Gerar Plano', o sistema deve salvar o ID do plano gerado no perfil do roadmap do usuário.
- **Renderização Dinâmica:** Na página `/dashboard/my-launch`, crie um componente que alterna entre tarefas de configuração e o conteúdo do plano de vídeo conforme o dia atual.
- **Checklists Integrados:** Mova o checklist de 15 itens da Ajuda para a Fase 1 (Dias 1-7) e o checklist de Otimização de Vídeo para a Fase 3 (Dias 12-21).
- **UX:** O usuário deve sentir que o Roadmap evoluiu de 'configuração' para 'roteiro de vídeo' naturalmente.

---

### Por que isso resolve o seu problema?
1. **Centralização:** O usuário tem um único lugar para ir: "Meu Lançamento".
2. **Contexto:** Ele não vê um roteiro de vídeo "do nada". Ele vê o roteiro no Dia 12, depois de o sistema ter explicado por que aquele roteiro foi gerado (baseado nos outliers que ele mesmo escolheu no Dia 9).
3. **Engajamento:** O sistema "guia pela mão". Se ele não fizer o básico, ele não ganha o bônus (o roteiro da IA).
