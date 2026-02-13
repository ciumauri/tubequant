# Como os dados do YouTube são carregados (sem mock)

Os dados do YouTube no TubeQuant vêm da **YouTube Data API v3**. Nada é mocado no fluxo principal do dashboard/rastreador.

---

## 1. Quando os dados do YouTube entram

### Ao adicionar um canal (Rastreador)

1. **Front:** usuário informa ID do canal (ex.: `UCxxx`) ou handle (ex.: `@canal`).
2. **Backend:** `POST /api/channels` → `ChannelService.add_channel()`:
   - Se for handle, resolve para Channel ID com **YouTube API** (`resolve_handle_to_channel_id`).
   - Busca dados do canal com **YouTube API** via `YouTubeCacheService.get_or_fetch_channel_data(channel_id)`:
     - Tenta cache (tabela `youtube_cache` ou Redis, se configurado).
     - Se não houver cache válido, chama `fetch_channel_details(channel_id)` → **YouTube Data API v3** (`channels.list` com `snippet,statistics`).
   - Cria/atualiza o canal no DB e associa ao usuário.
   - Salva snapshot do dia (views, subs) para crescimento 7d.

**Arquivos:** `apps/api/app/services/channel_service.py`, `youtube_resolve.py`, `youtube_cache_service.py`.

### Ao atualizar o dashboard (botão “Atualizar”)

1. **Front:** chama `POST /api/dashboard/refresh` (ex.: ao clicar em “Atualizar” no dashboard).
2. **Backend:** `JobsService.run_refresh_for_user(user_id)`:
   - Lista os canais do usuário.
   - Para **cada canal**, chama `fetch_channel_videos(channel_id)` → **YouTube Data API v3**:
     - `search.list` (vídeos do canal, ordenados por data).
     - `videos.list` (snippet + statistics por vídeo).
   - Persiste/atualiza vídeos e métricas no DB (`video_repo.create_or_update`, `add_metrics_record`).
   - Calcula VPH e marca outliers (vídeos com VPH acima do limiar do canal).
   - Retorna `channels_processed`, `videos_updated`, `metrics_added`, `outliers_set`.

**Arquivos:** `apps/api/app/services/jobs_service.py`, `youtube_videos.py`, `api/dashboard.py` (POST `/refresh`).

---

## 2. Dados “iniciais” que você vê no dashboard

- **Resumo (cards):** `GET /api/dashboard/summary` → lê **só do banco** (canais do usuário, contagem de vídeos, média VPH, total de outliers). Não chama a YouTube API.
- **Outliers / tabela:** `GET /api/dashboard/outliers` → lê **só do banco** (vídeos com `is_outlier=true` dos canais do usuário).

Ou seja: o dashboard mostra dados que **já foram** buscados da YouTube e salvos no DB quando:
1. O usuário **adicionou** os canais (dados do canal), e  
2. O usuário (ou um job) **rodou o refresh** (vídeos + métricas + VPH + outliers).

Se o usuário nunca adicionou canais, o resumo fica em zero. Se adicionou mas nunca deu “Atualizar”, não há vídeos/outliers até o primeiro refresh.

---

## 3. Fluxo prático para ter dados reais (não mocados)

1. **Configurar no backend:** `YOUTUBE_API_KEY` no `.env` (chave com acesso à YouTube Data API v3).
2. **Usuário:** entra no **Rastreador de Canais** e **adiciona** um ou mais canais (ID ou @handle).
3. **Backend:** na hora de adicionar, busca dados do canal na YouTube e grava no DB (e cache).
4. **Usuário:** vai ao **Dashboard** e clica em **“Atualizar”** (ou o sistema chama `POST /api/dashboard/refresh`).
5. **Backend:** para cada canal do usuário, busca vídeos na YouTube, salva no DB e calcula VPH/outliers.
6. Depois disso, **resumo e outliers** vêm do DB; o front só chama `GET /api/dashboard/summary` e `GET /api/dashboard/outliers`.

Não há mock nesse fluxo: canal → YouTube API → DB; vídeos → YouTube API → DB → summary/outliers.

---

## 4. Onde há mock (fora desse fluxo)

- **Starter (backend):** em `starter_service.py` há um comentário/valor mock em um cálculo; não substitui os dados de canais/vídeos do YouTube.
- **Front:** em **Earnings estimator** e **Hybrid data config** podem existir dados mock ou fallback quando a API correspondente não está disponível ou para demonstração; são telas específicas, não o fluxo de “dados do YouTube” do dashboard/rastreador.

---

## 5. Resumo rápido

| Ação | Onde | Fonte dos dados |
|------|------|------------------|
| Adicionar canal | Rastreador → `POST /api/channels` | YouTube Data API v3 (canal) → DB |
| Atualizar dashboard | Dashboard → `POST /api/dashboard/refresh` | YouTube Data API v3 (vídeos) → DB → VPH/outliers |
| Ver resumo / outliers | Dashboard → `GET /api/dashboard/summary`, `.../outliers` | Apenas DB (dados já carregados antes) |

Para “carregar os dados do YouTube inicialmente” de forma não mocado: **adicione canais no Rastreador** e depois **execute o refresh do dashboard** (botão Atualizar). A partir daí, o que aparece no dashboard é baseado nesses dados reais do YouTube.
