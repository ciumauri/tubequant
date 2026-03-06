# Motor G: Simulador de CTR (CTR Predictor)

O **Motor G** analisa a combinação **thumbnail + título** do vídeo e devolve uma nota (0–100), status (flop_risk / potencial / viral_ready), pontos fortes, sugestão de ajuste e dicas do expert. Usa **Gemini Vision** para “enxergar” a thumbnail.

---

## Objetivo

Dar feedback imediato se a combinação thumb + título tende a “vencer o jogo” ou está “flopada”, antes de publicar. O usuário pode comparar versões (incluindo as geradas com Imagen 4 vs Nano Banana 2 no histórico) e refinar título e thumb.

---

## Backend

### Endpoint

**POST** `/api/llm/predict-ctr`

- **Body:** `PredictCTRRequest` → `image_url` (data URL ou URL pública da thumbnail), `video_title`.
- **Resposta:** `PredictCTRResponse` → `score`, `status_key`, `strengths`, `suggestion`, `tips`.

O backend chama o serviço de LLM em modo **visão** (análise de imagem + texto). O prompt instrui o modelo a avaliar clareza, curiosidade e emoção do par thumb + título e retornar um JSON com os campos acima.

### Arquivo

- `apps/api/app/api/llm.py`: schemas `PredictCTRRequest`, `PredictCTRResponse`; constante `CTR_PREDICT_SYSTEM`; endpoint `predict_ctr` (Motor G).

---

## Frontend

### API (starter.ts)

- **predictCTR({ image_url, video_title }): Promise<CTRPredictResponse>**  
  Chama `POST /api/llm/predict-ctr`.

### Central do Kit Viral

- Na seção “Análise de Performance (CTR)”, o usuário clica em **“Analisar CTR (Thumb + Título)”**.
- São enviados `kit.generated_image_url` (thumbnail gerada pelo Motor E) e o título (campo editável ou vindo do kit).
- Exibição: gauge 0–100, badge de status, pontos fortes, sugestão e lista de dicas.

### Meu Lançamento (CTR Advisor)

- Nos Dias 9–18, em cada vídeo há o bloco **“Estratégia de Clique (CTR Advisor)”**.
- Campo de título (editável) + botão **“Analisar”**.
- Resposta inclui score, título melhorado (clique para usar), conceito de thumbnail e texto sugerido para a thumb (`thumbnail_concept`, `thumbnail_text`), usados depois no Motor E e no Kit Viral.
- O **score** do CTR Advisor é calculado no backend a partir das três dimensões (Clareza, Curiosidade, Emoção, 0–10 cada): `score = round((clarity + curiosity + emotion) / 3 * 10)` (0–100), para ficar coerente com as barras exibidas (ex.: 9, 8, 7 → 80).

---

## Resumo

| Item | Onde |
|------|------|
| Endpoint | `POST /api/llm/predict-ctr` |
| Entrada | Thumbnail (image_url) + título do vídeo |
| Saída | score, status_key, strengths, suggestion, tips |
| UI Kit Viral | Gauge + status + dicas na seção “Análise de Performance (CTR)” |
| UI Meu Lançamento | CTR Advisor por vídeo: título, analisar, título melhorado, conceito e texto da thumb |

O histórico de thumbnails (`ThumbnailHistory`) guarda `model_used` e `tier_at_generation`, permitindo comparar no simulador versões geradas com Imagen 4 vs Nano Banana 2.
