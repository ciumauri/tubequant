# Como o Earnings Estimator calcula a estimativa

Este documento descreve **exatamente** como a estimativa de ganhos é feita no `AdvancedEarningsEstimator`, após as correções para canais de alta frequência (ex.: CazéTV).

---

## Fórmula final

```
ganhos_mensais_min = (views_mensais_estimadas / 1000) * CPM_min
ganhos_mensais_max = (views_mensais_estimadas / 1000) * CPM_max
ganhos_mensais_avg = (views_mensais_estimadas / 1000) * CPM_avg
```

Ou seja: **receita = (views por mês / 1000) × CPM (em USD)**.  
Tudo depende de:
1. **Views mensais estimadas** — prioridade: snapshot 30d > uploads reais no DB > fórmula com teto dinâmico
2. **CPM (min/avg/max)** — nicho do UserChannel ou inferido por `topic_ids` (YouTube) ou default

---

## 1. Views mensais estimadas (`_estimate_monthly_views`)

**Ordem de prioridade:**

### 1.1 Snapshots (dado real)

- Se existir snapshot **hoje** e snapshot **há 30 dias** em `channel_metrics_snapshots`:
  - **views_mensais = view_count_hoje − view_count_30d_atrás**
- Reflete o crescimento real do canal no período (inclui catálogo + novos uploads).

### 1.2 Uploads reais no DB

- Se **não** houver snapshots suficientes:
  - Conta quantos vídeos do canal têm `published_at` nos últimos 30 dias (`VideoRepository.count_published_since`).
  - Se esse número for > 0 e o canal tiver `view_count` e `video_count`:
  - **views_mensais = (view_count / video_count) × uploads_últimos_30d**
- Usa frequência real de publicação quando temos vídeos sincronizados no DB.

### 1.3 Fallback com teto dinâmico

- Se não houver snapshots nem contagem de uploads no DB:
  - `média_views_por_vídeo = view_count / video_count`
  - **uploads_por_mês** por faixa (teto dinâmico, não fixo em 30):
    - `video_count > 10000` → `min(400, max(30, video_count // 50))` (até 400/mês)
    - `video_count > 1000` → `min(200, max(30, video_count // 30))`
    - `video_count > 100` → 15
    - senão → 8
  - **views_mensais = média_views_por_vídeo × uploads_por_mês**
- Ajuste opcional: se existir `avg_views_baseline` e a razão estiver entre 0,5 e 2,0, usa `avg_views_baseline * 30`.

---

## 2. CPM (`get_cpm_for_channel`)

**Fonte:** tabela `cpm_configs` (por nicho + país), com cache em memória.

- **Nicho:**
  1. Se o canal está rastreado e tem `UserChannel.category` → usa essa categoria.
  2. Se não: usa **topic_ids** (YouTube `topicDetails.topicIds`, URLs Wikipedia) quando disponíveis (da API ou passados pelo endpoint).
  3. Mapeamento em `YOUTUBE_TOPIC_TO_NICHE`: ex. `Sports` → `esportes`, `Video_game` → `jogos`, `Entertainment` → `entretenimento`, `Finance` → `financas`, etc.
  4. Se não houver nicho inferido → **`"default"`**.
- **País:** parâmetro da estimativa (ex.: US, BR); default **`"us"`**.
- **Ordem de busca em cpm_configs:**  
  `(niche + country)` → `(niche + us)` → `(default + country)` → `(default + us)`.
- **Se nenhum config bater:** fallback fixo **CPM min = 0,5, max = 2,5, avg = 1,5** (USD).

**Fonte de referência para valores de CPM por nicho/país:** [LenosTube – YouTube CPM & RPM Rates 2025](https://www.lenostube.com/en/youtube-cpm-rpm-rates/). O seed `apps/api/app/scripts/seed_cpm_data.py` usa esses benchmarks (source: `lenostube_2025`).

---

## 3. Fluxo completo (ordem no código)

1. Resolver e garantir canal no DB (URL/handle → UC...; criar canal se não existir; obter `topic_ids` quando for chamada `get_channel_details`).
2. Obter CPM (min, max, avg) para `channel_id` + `country_code`, usando nicho do UserChannel ou inferido por `topic_ids` (ou API quando `youtube_api_key` disponível) ou default.
3. Calcular `estimated_monthly_views = _estimate_monthly_views(channel, period_days)` (snapshot 30d → uploads reais → fórmula com teto dinâmico).
4. Aplicar a fórmula de ganhos: `earnings_* = (estimated_monthly_views / 1000) * cpm_*`.
5. Projeção anual = `earnings_monthly_* * 12`.
6. Confiança é calculada separadamente (volume de views, quantidade de vídeos, baseline).

---

## 4. Resumo para auditoria

| Etapa              | O que usamos                                                                 | Nota |
|--------------------|-------------------------------------------------------------------------------|------|
| Views mensais      | 1) Delta snapshot 30d 2) Contagem de uploads nos últimos 30d no DB 3) Fórmula com teto dinâmico (até 400/mês) | Dados reais quando há snapshots ou vídeos no DB. |
| Uploads por mês    | Contagem real no DB ou teto dinâmico por faixa de `video_count`               | Não há mais teto fixo de 30. |
| CPM                | cpm_configs por nicho+país; nicho = UserChannel ou inferido por topic_ids    | Canais não rastreados podem usar CPM do nicho (ex.: esportes) via topic_ids. |
| Nicho              | UserChannel.category > topic_ids (YouTube) > default                         | topic_ids vêm de `get_channel_details` (part `topicDetails`). |

Com isso o estimador passa a refletir melhor canais de alta frequência e nichos específicos (ex.: esportes) mesmo sem estarem em “Meus Canais”.
