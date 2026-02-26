# 📑 TUBEQUANT: ESPECIFICAÇÃO DE IMPLEMENTAÇÃO (VALIDAÇÃO & ROADMAP)

## ✅ CHECKLIST DE IMPLEMENTAÇÃO

| Item | Status | Notas |
|------|--------|-------|
| **2.1** Magic Score (0-100) | ✅ Feito | `calculate_magic_score` em `magic_score_service.py` — Volume (60%) + Dificuldade (40%) + bónus canal pequeno |
| **2.2** Selo 🔥 OUTLIER | ✅ Feito | `is_outlier(view_count, channel_sub_count)` quando `views > subs × 10` |
| **2.3** Seed Keywords | ⏳ Pendente | Sugestões iniciais por categoria (Finanças, Tecnologia, Desporto) |
| **3** Dia 1 Stepper (4 tarefas) | ✅ Feito | 1.1 Alerta, 1.2 Pesquisa 3x, 1.3 Favoritar 3 outliers, 1.4 Escolher nicho |
| **3** Botão "Concluir Dia 1" bloqueado | ✅ Feito | Só ativa quando 4 tarefas concluídas (incl. 3 favoritos) |
| **4** Card Alerta de Viabilidade | ✅ Feito | Tarefa 1.1 lista nichos a evitar (Compilações, Kids, Meditação, etc.) |
| **5** Integração nicho → Planos | ✅ Feito | `updateLaunch(niche_id)` → gerador usa `UserLaunch.niche_id` (Dias 9-18) |
| **Explorador** Busca + Magic Score + Outliers | ✅ Feito | Busca em tempo real (sem salvar no banco) em `/dashboard/niches?launch_id=X` |
| **Migration 025** | ✅ Feito | `view_count`, `channel_id`, `channel_sub_count` em scraped; `user_launch_outlier_favorites`; `user_launch_validation_progress` |

---

## 1. OBJETIVO TÉCNICO

Unificar o sistema de "Escolha de Nicho" do Starter AI com ferramentas de análise de dados (Magic Score e Outliers), garantindo que o utilizador valide a viabilidade do canal antes de prosseguir no Roadmap de 21 dias.

---

## 2. MOTOR DE INTELIGÊNCIA: MAGIC SCORE & KEYWORDS

O Explorador de Nichos (`/dashboard/niches`) deve funcionar como um validador de palavras-chave.

### 2.1 Fórmula do Magic Score (0-100)

Implementar no backend a lógica para calcular o potencial de uma palavra-chave:

- **Volume (Peso 60%):** Calculado com base no VPH (Views Per Hour) médio dos 10-20 vídeos mais recentes.
- **Dificuldade (Peso 40%):** Analisar o `subscriber_count` médio dos canais no ranking.
  - **Bónus de Oportunidade:** Se houver canais com < 50k subscritores com VPH alto, a dificuldade deve baixar drasticamente (indica que um canal pequeno pode ganhar views).

### 2.2 Identificador de Outliers

Adicionar uma lógica visual nos resultados de busca:

- **Selo 🔥 OUTLIER:** Ativar quando `Video_Views > (Channel_Subscribers * 10)`.
- **Propósito:** Mostrar ao utilizador que aquele conteúdo "furou a bolha" e o nicho aceita novos players.

### 2.3 Seed Keywords (Sugestões Iniciais)

O sistema deve sugerir termos de "cauda longa" para evitar que o utilizador comece do zero:

- **Finanças:** "Investir com pouco dinheiro", "Cartão de crédito aprovação imediata".
- **Tecnologia:** "Melhores ferramentas IA 2026", "Review [Gadget]".
- **Desporto:** "Cortes de podcasts desportivos", "Análise tática [Equipa]".

---

## 3. ROADMAP GAMIFICADO: MEU LANÇAMENTO

Refatorar a página `/dashboard/my-launch` para ser um fluxo de missões bloqueadas.

### Dia 1: Validação de Nicho (Ações Reais)

O utilizador não pode apenas "marcar como feito". Ele deve completar:

1.  **Tarefa 1.1 - Guia de Nichos Proibidos:** Exibir alerta sobre nichos de baixo CPM (Compilações, Kids, Meditação, Motivacional Genérico).
2.  **Tarefa 1.2 - Pesquisa de Keywords:** O utilizador deve pesquisar pelo menos 3 termos no Explorador.
3.  **Tarefa 1.3 - Salvar Outliers:** O utilizador deve favoritar pelo menos 3 vídeos marcados com o selo "🔥 OUTLIER".
4.  **Tarefa 1.4 - Decisão Final:** Escolher o nicho (dropdown) que será usado para gerar os futuros Planos de Conteúdo.

---

## 4. PROMPT DE EXECUÇÃO PARA O CURSOR

> "Cursor, implementa a refatoração do sistema de validação seguindo estas regras:
>
> 1. **Backend:** Cria a função `calculate_magic_score` que cruza VPH com Autoridade do Canal (Subscritores).
> 2. **Explorador:** Adiciona uma barra de busca de vídeos/keywords que retorne o Magic Score e destaque os vídeos 'Outliers'.
> 3. **My Launch:** Transforma o Dia 1 num Stepper funcional. O botão de 'Concluir Dia 1' só deve ser ativado se o utilizador tiver 3 vídeos favoritados no banco de dados.
> 4. **UI:** No início da escolha de nicho, mostra um card de 'Alerta de Viabilidade' listando nichos a evitar (baixo RPM/risco de monetização).
> 5. **Integração:** Garante que o nicho escolhido aqui seja o 'Input' principal para o gerador de Planos de Conteúdo nos Dias 12-21."
