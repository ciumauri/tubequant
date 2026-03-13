# Motor E: Geração de Thumbnail (Híbrido Standard / Pro / Cloudflare)

O **Motor E** gera thumbnails para YouTube usando três opções: **Standard (Imagen 4)**, **Pro (Nano Banana 2)** e **Cloudflare (Workers AI)**. Com storage configurado, as imagens são salvas no servidor e o utilizador pode baixá-las.

---

## Objetivo

- **Standard (Imagen 4 – Grátis):** 25 requisições/dia no plano Basic da API Google. Bom para fotos e ilustrações limpas.
- **Pro (Nano Banana 2 – Requer Key):** Melhor para composição e transferência de estilo. Usa a cota da API do usuário (até 100/dia no TubeQuant).
- **Cloudflare (Workers AI):** Geração via Worker próprio; não exige API key Gemini. Imagens podem ser salvas em storage local e baixadas. Ver **docs/CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md**.

O histórico de qual motor foi usado em cada geração é salvo no banco para comparação no Simulador de CTR (Motor G).

---

## Backend

### Serviço de imagem

**Arquivo:** `apps/api/app/services/image_service.py`

- **Standard:** `MODEL_IMAGEN_4_GENERATE = "imagen-4.0-generate-001"` — chamada via `client.models.generate_images()` (API Imagen).
- **Pro:** `MODEL_NANO_BANANA_2 = "gemini-3.1-flash-image-preview"` — chamada via `client.models.generate_content()` (Gemini Image).

**Função unificada:** `generate_thumbnail_image(prompt, api_key, aspect_ratio, tier="standard"|"pro")`  
Retorna `(data_url, model_used_label)` para persistir no histórico (`"Imagen 4"` ou `"Nano Banana 2"`).

**Tratamento de erros:**

- Imagen “only available on paid plans”: mensagem sugere usar Pro (Nano Banana 2) ou ativar faturamento em https://ai.dev/projects.
- Quota Imagen 4 (25/dia): mensagem sugere usar Pro para mais gerações.
- Quota Nano Banana 2: mensagem sugere Standard (Imagen 4) ou verificar https://ai.dev/rate-limit.

### Endpoints (llm.py)

- **POST** `/api/llm/generate-thumbnail`  
  - Body: `ThumbnailGenerateRequest` → `title`, `niche`, `thumbnail_text_hint`, `model_tier` (`"standard"` | `"pro"` | `"cloudflare"`), `project_id`.  
  - Resposta: `image_url`, `download_url` (se storage ativo), `prompt_used`, `thumbnail_text`, `model_used`, `tier_at_generation`, `quota_remaining`.  
  - Standard/Pro exige API key Gemini; Cloudflare usa Worker próprio. Pro exige plano Creator/Pro/Enterprise.

- **POST** `/api/llm/generate-thumbnail-async`  
  - Dispara geração em background (BackgroundTasks). Body igual a `generate-thumbnail` (não suporta `concept_only=true`).  
  - Resposta imediata: `{ task_id, status_url }`. Polling em **GET** `/api/llm/image-task-status/{task_id}` para progresso e resultado. Ver **docs/IMAGE_ASYNC_FLOW.md**.

- **GET** `/api/llm/image-task-status/{task_id}`  
  - Status da tarefa de imagem (`thumbnail` ou `image`): `status`, `progress`, `current_step`, `result_image_url`, `result_download_url`, `result_metadata`, `error_message`.

- **GET** `/api/llm/thumbnail-quota`  
  - Retorna `free` (Standard: used, limit 25, remaining) e `pro` (used, limit 100, remaining, available).

- **GET** `/api/llm/thumbnail-history`  
  - Lista histórico do usuário com `model_used`, `tier_at_generation`, `image_url`, `ctr_score`, etc.

### Quotas e histórico

- **THUMBNAIL_QUOTA_STANDARD_PER_DAY = 25** (Imagen 4).  
- **THUMBNAIL_QUOTA_PRO_PER_DAY = 100** (Nano Banana 2).  
- Contagem por `tier_at_generation` em `ThumbnailHistory`; para “standard” considera também registros antigos com `tier_at_generation = "free"`.

**Tabela:** `thumbnail_history` — `user_id`, `project_id`, `image_url`, `model_used`, `prompt_text`, `ctr_score`, `tier_at_generation`, `created_at`.

---

## Frontend

### Central do Kit Viral

- Seletor **Standard (Imagen 4 - Grátis)** / **Pro (Nano Banana 2 - Requer Key)** no card “Estratégia de Thumbnail”.
- Botão **“Gerar Thumbnail Viral com IA”** usa fluxo assíncrono: chama `generateThumbnailAsync`, faz polling em `getImageTaskStatus` e exibe barra de progresso + `current_step` até concluir.
- Quando a última geração foi Standard e o Pro está disponível: botão **“Refazer com Nano Banana Pro”**.
- Exibição do modelo usado e quota restante (por tier).

### Meu Lançamento (Dias 9–18)

Em cada aba de vídeo (1º, 2º, 3º vídeo do dia):

- **Gerar guia de cenas** — chama `generateVisualScript(script)`, salva no storage com `visual_scenes` e redireciona para o Kit Viral.
- **Gerar thumbnail** — chama `generateThumbnail({ title, niche, thumbnail_text_hint, model_tier: 'standard' })`, salva `generated_image_url` no storage e redireciona para o Kit Viral.
- **Copiar para ElevenLabs** — copia o roteiro para a área de transferência.
- **Abrir no Kit Viral** — preenche o storage com script, título, nicho e conceito/texto do CTR Advisor e navega para `/dashboard/kit-viral`.

---

## Resumo

| Item | Onde |
|------|------|
| Standard (25/dia) | Imagen 4 Generate — `imagen-4.0-generate-001` |
| Pro (100/dia) | Nano Banana 2 — `gemini-3.1-flash-image-preview` |
| Histórico | `ThumbnailHistory` com `model_used` e `tier_at_generation` |
| Async (thumbnail) | POST `generate-thumbnail-async`, GET `image-task-status/{task_id}`; ver **docs/IMAGE_ASYNC_FLOW.md** |
| UI principal | Kit Viral: seletor Standard/Pro + quota + barra de progresso + “Refazer com Nano Banana Pro” |
| UI Meu Lançamento | Por vídeo: Gerar cenas, Gerar thumbnail, Copiar ElevenLabs, Abrir Kit Viral |

Ref.: https://ai.google.dev/gemini-api/docs/image-generation e https://ai.google.dev/gemini-api/docs/imagen
