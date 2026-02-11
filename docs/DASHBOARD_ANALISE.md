# Análise do Dashboard — o que temos e o que precisamos

## 1. Estrutura atual do dashboard

- **Página:** `app/dashboard/page.tsx` — protege rota (redirect se não logado), renderiza `DashboardShell`.
- **Shell:** `dashboard-shell.tsx` — sidebar + header + conteúdo que troca por **página interna** (não por rota).
- **Navegação interna:** `navigation-context.tsx` — `currentPage`: `dashboard` | `explorar-nichos` | `rastreador-canais` | `configuracoes`.

Ou seja: uma única rota `/dashboard` e 4 “telas” trocadas no cliente.

---

## 2. Por tela — estado atual vs. o que falta

### 2.1 Dashboard (home do dashboard)

| Elemento | Estado | O que falta |
|----------|--------|-------------|
| **SummaryCards** | Dados fixos (12.847 vídeos, 3.241 VPH, 38 outliers) | API de **resumo** (totais por usuário: vídeos monitorados, média VPH, outliers hoje). Backend: endpoint tipo `GET /api/dashboard/summary`. |
| **OutlierTable** | Lista mock (6 vídeos com título, canal, VPH, sparkline) | API de **outliers**: listar vídeos com `is_outlier=true` do usuário (dos canais que ele rastreia). Backend: `GET /api/videos?outliers=true` ou `GET /api/dashboard/outliers`. Frontend: buscar com token, substituir mock, link para YouTube (usar `video.id` como ID do YouTube). |

### 2.2 Rastreador de Canais

| Elemento | Estado | O que falta |
|----------|--------|-------------|
| **Stats (4 cards)** | Fixos (6 canais, 6.050 VPH, 9.7M views, 3 crescendo) | Calcular a partir dos **canais do usuário** (já temos `GET /api/channels`). Opcional: agregados no backend (ex.: `GET /api/channels/stats`). |
| **Busca** | Filtra lista local | Manter; quando a lista vier da API, filtrar no cliente (ou backend com `?search=`) |
| **Botão "Adicionar Canal"** | Só UI | Modal ou página: input **ID ou URL do canal** → chamar `POST /api/channels` com `channel_id`. Validar formato (ex.: UC…). Opcional: buscar dados do canal na YouTube Data API e preencher título/thumbnail. |
| **Tabela de canais** | Lista mock (6 canais com nome, handle, VPH, trend, etc.) | **Substituir por dados reais:** `GET /api/channels` (já existe). Mapear `Channel` (id, title, thumbnail_url, custom_url, sub_count, avg_views_baseline, last_updated) para a UI. Remover canal: `DELETE /api/channels/:id`. Links para YouTube: `https://youtube.com/channel/{id}`. |
| **Trend (sparkline)** | Mock (array de números) | Quando tivermos **métricas no tempo** (ex.: `metrics_history` agregado por canal ou por vídeo), endpoint tipo `GET /api/channels/:id/trend` ou dados no próprio canal. Por enquanto pode ficar vazio ou mock. |

### 2.3 Explorar Nichos

| Elemento | Estado | O que falta |
|----------|--------|-------------|
| **Cards de nichos** | Mock (8 nichos: nome, categoria, VPH, canais, saturação, crescimento, “hot”) | **Não temos modelo de “nicho” no backend.** Nicho = agrupamento por categoria/tema (ex.: “IA”, “Finanças”). Opções: (1) Backend: tabela `niches` + relação canal–nicho; (2) Ou tela “Explorar” como **lista de canais sugeridos/trending** (ex.: canais públicos ordenados por VPH). Para MVP: deixar mock ou simplificar para “canais em alta” (top canais por VPH). |

### 2.4 Configurações

| Elemento | Estado | O que falta |
|----------|--------|-------------|
| **Perfil** | Nome/email fixos (“João da Silva”, “joao@email.com”) | Usar **dados do usuário logado** (`useAuth().user`: id, email, role). Backend: `PATCH /api/auth/me` ou `PATCH /api/users/me` para nome (se adicionarmos campo `name` no User). Por agora: exibir email e role. |
| **Plano** | “TubeQuant Pro”, R$ 97/mês | Sem plano/assinatura no backend. Manter placeholder ou esconder até existir billing. |
| **Notificações** | Toggles locais (estado React) | Persistir preferências: backend `user_preferences` (ou campos no User) + `GET/PATCH /api/users/me/preferences`. Opcional para MVP. |
| **Preferências** | Idioma, timezone, limite VPH | Idem: salvar no backend (ex.: `preferences.vph_threshold`) e usar no analyzer. Opcional para MVP. |
| **Segurança** | Alterar senha, 2FA, sessões | Alterar senha: `PATCH /api/auth/me/password` (backend). 2FA e sessões: fase posterior. |

---

## 3. Backend — o que já existe vs. o que criar

| Já existe | Criar |
|-----------|--------|
| `GET /api/channels` — lista canais do usuário | `GET /api/dashboard/summary` (ou lógica no front a partir de channels + videos) |
| `POST /api/channels` — adiciona canal (body: `channel_id`) | `GET /api/videos` ou `GET /api/dashboard/outliers` (vídeos com `is_outlier=true` dos canais do usuário) |
| `DELETE /api/channels/:id` | (opcional) `GET /api/channels/stats` (agregados) |
| Auth (JWT, /me) | (fase 2) Preferências do usuário, alterar senha, nichos |

---

## 4. Ordem sugerida de implementação

1. **Rastreador de Canais (dados reais)**  
   - Frontend: `lib/api/channels.ts` — `listChannels()`, `addChannel(data)`, `removeChannel(id)` com token.  
   - Rastreador: buscar `listChannels()` no mount, substituir mock; botão “Adicionar Canal” → modal com input → `addChannel` → refetch; remover canal → `removeChannel` → refetch.  
   - Stats dos 4 cards: calcular no front a partir da lista (total canais, média de `avg_views_baseline`, etc.) ou endpoint agregado depois.

2. **Dashboard: resumo e outliers**  
   - Backend: `GET /api/dashboard/summary` (contagem de vídeos, média VPH, contagem outliers); `GET /api/dashboard/outliers` (lista de vídeos com `is_outlier=true` dos canais do usuário).  
   - Frontend: SummaryCards e OutlierTable consumindo esses endpoints; tratar loading e lista vazia.

3. **Configurações: perfil real**  
   - Configurações: aba Perfil usar `useAuth().user` (email, role). Esconder ou placeholder para “Plano” até ter billing.

4. **Explorar Nichos**  
   - Manter mock por enquanto ou virar “Top canais por VPH” (lista de canais públicos) quando houver endpoint/worker.

5. **Detalhes e polish**  
   - Links reais para YouTube (canal e vídeo).  
   - Thumbnails quando o backend tiver `thumbnail_url`.  
   - Tratamento de erro (toast), loading e estados vazios em todas as listas.

---

## 5. Resumo do que vamos precisar

- **Frontend**
  - `lib/api/channels.ts` (list, add, remove) com auth.
  - `lib/api/dashboard.ts` (ou `api/summary.ts` + `api/outliers.ts`) para resumo e outliers.
  - Rastreador: integrar com API de canais + modal “Adicionar canal”.
  - Dashboard home: integrar SummaryCards e OutlierTable com API.
  - Configurações: perfil com dados do `user` (email/role).
- **Backend**
  - Endpoints de dashboard: `GET /api/dashboard/summary`, `GET /api/dashboard/outliers` (ou equivalente em `/api/videos?outliers=true`).
  - (Opcional) `GET /api/channels/stats` para agregados do rastreador.
- **Dados**
  - Outliers só aparecem quando o worker (scraper + analyzer) estiver preenchendo `videos.last_vph`, `videos.is_outlier` e `metrics_history`. Até lá, endpoints podem retornar vazios ou dados de teste.

Se quiser, o próximo passo é implementar o item 1 (Rastreador com API de canais) no código.
