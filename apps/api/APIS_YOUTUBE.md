# APIs do YouTube (3)

Referência das três APIs do Google usadas para dados do YouTube:

---

## 1. YouTube Data API v3

- **Uso:** canais, vídeos, playlists, busca, metadados (ex.: resolução de handle @nome → channel ID).
- **Autenticação:** API Key.
- **Config:** `YOUTUBE_API_KEY` no `.env` (mesmo projeto onde a API foi habilitada).
- **Habilitar a API:** no [Google Cloud Console](https://console.cloud.google.com/) → **APIs e Serviços** → **Biblioteca** → pesquise **"YouTube Data API v3"** → **Ativar**. Link direto: [youtube.googleapis.com](https://console.cloud.google.com/apis/library/youtube.googleapis.com). Se a API não estiver ativa, chamadas como `channels.list` retornam erro "blocked".
- **Quota:** 10.000 unidades/dia (cota padrão).
- **Doc:** [YouTube Data API v3](https://developers.google.com/youtube/v3)

---

## 2. YouTube Analytics API

- **Uso:** relatórios sob demanda (`reports.query`), métricas (views, subscribersGained, estimatedMinutesWatched), dimensão `day`.
- **Autenticação:** OAuth 2.0 (usuário dono do canal). O login com Google já solicita os escopos necessários.
- **Escopos usados no TubeQuant:** `youtube.readonly` (canal do usuário) + `yt-analytics.readonly` (relatórios).
- **Base URL:** `https://youtubeanalytics.googleapis.com/v2`
- **Doc:** [Referência – YouTube Analytics API](https://developers.google.com/youtube/analytics/reference?hl=pt-br)
- **Nota:** Endpoints de analytics do canal do usuário foram removidos (funcionalidade focada em múltiplos canais rastreados).

---

## 3. YouTube Reporting API

- **Uso:** jobs de relatórios em massa, download de relatórios agendados.
- **Autenticação:** OAuth 2.0.
- **Escopos:** `yt-analytics.readonly`, `yt-analytics-monetary.readonly`.
- **Base URL:** `https://youtubereporting.googleapis.com`
- **Fluxo:** `reportTypes.list` → `jobs.create` → `jobs.reports.list` → GET no `downloadUrl`.
- **Doc:** [Referência – YouTube Reporting API](https://developers.google.com/youtube/reporting/v1/reference/rest?hl=pt-br)

---

Para VPH e outliers, o backend pode combinar **Data API v3** (metadados de vídeos/canais) com **Analytics API** (métricas por vídeo/canal) ou **Reporting API** (relatórios em lote).
