# Cloudflare Image Worker, Storage e Previews de Cenas

Integração do **Cloudflare Image Worker** (Workers AI) para geração de imagens, **storage local** das imagens geradas e **previews das cenas** no Guia Viral de Produção.

---

## Visão geral

- **Cloudflare não persiste imagens**: o Worker devolve os bytes na resposta. A API TubeQuant, quando configurada, grava as imagens em disco e expõe um endpoint de download.
- **Thumbnail**: três tiers — Standard (Imagen 4), Pro (Nano Banana 2), **Cloudflare** (Workers AI). Com storage ativo, a thumb é salva e o utilizador pode baixar.
- **Cenas (B-Roll)**: em cada linha do Guia de Produção é possível **gerar imagem** a partir do prompt; a preview fica visível na tabela e pode ser baixada.

---

## Backend

### Configuração (.env)

| Variável | Descrição |
|----------|-----------|
| `CLOUDFLARE_IMAGE_WORKER_URL` | URL do Worker (ex.: `https://cloudflare-image.xxx.workers.dev`) |
| `CLOUDFLARE_IMAGE_WORKER_API_KEY` | Secret do Worker para `Authorization: Bearer` |
| `GENERATED_IMAGES_STORAGE_PATH` | Diretório local para salvar imagens (ex.: `storage/generated`). Se vazio, não salva — só retorna data URL. |

### Worker Cloudflare

- **Pasta:** `workers/cloudflare-image/`
- **Deploy:** `npm run deploy` (usa `CLOUDFLARE_API_TOKEN` para Wrangler).
- **Secret da API key:** `npm run secret` para definir `CLOUDFLARE_IMAGE_WORKER_API_KEY` no Worker.
- Ver `workers/cloudflare-image/README.md` para passos completos.

### Serviços

- **`app/services/cloudflare_image_service.py`**  
  `generate_image_cloudflare_worker(prompt)` → retorna data URL (`data:image/jpeg;base64,...`) ou `None`.

- **`app/services/generated_image_storage.py`**  
  - `save_generated_image(bytes, user_id, prefix="thumb"|"scene", extension)` → grava ficheiro `{user_id}_{prefix}_{uuid}.jpg` no diretório configurado; retorna o `image_id` (nome do ficheiro).  
  - `get_generated_image_path(image_id, user_id)` → valida dono e retorna `Path` para servir.  
  - `data_url_to_bytes(data_url)` → converte data URL em `(bytes, extension)`.

### Endpoints (llm.py)

| Método | Rota | Descrição |
|--------|------|-----------|
| **GET** | `/api/llm/generated-image/{image_id}` | Download de imagem gerada (autenticado; só o dono). `image_id` = nome do ficheiro (ex.: `123_thumb_abc123.jpg`). |
| **POST** | `/api/llm/generate-image` | Gera imagem a partir de um prompt (Cloudflare Worker). Body: `{ "prompt": "..." }`. Resposta: `image_url` (data URL), `download_url` (path se storage ativo). |
| **POST** | `/api/llm/generate-image-async` | Dispara geração de imagem em background. Retorna `{ task_id, status_url }`. Polling em **GET** `/api/llm/image-task-status/{task_id}`. Ver **docs/IMAGE_ASYNC_FLOW.md**. |
| **POST** | `/api/llm/generate-thumbnail` | Gera thumbnail. `model_tier`: `"standard"` \| `"pro"` \| **`"cloudflare"`**. Resposta inclui `download_url` quando a imagem é salva no storage. |
| **POST** | `/api/llm/generate-thumbnail-async` | Dispara geração de thumbnail em background. Retorna `{ task_id, status_url }`. Polling em **GET** `/api/llm/image-task-status/{task_id}`. Ver **docs/IMAGE_ASYNC_FLOW.md**. |
| **GET** | `/api/llm/image-task-status/{task_id}` | Status da tarefa assíncrona (thumbnail ou image): `status`, `progress`, `current_step`, `result_image_url`, `result_download_url`, `result_metadata`, `error_message`. |

Para o tier **cloudflare** em thumbnail não é necessária API key Gemini; são usados apenas `CLOUDFLARE_IMAGE_WORKER_*`. Standard e Pro continuam a usar Gemini (Imagen 4 / Nano Banana 2) e, com `GENERATED_IMAGES_STORAGE_PATH` definido, também gravam no storage e devolvem `download_url`.

---

## Frontend

### Thumbnail (Kit Viral)

- Seletor de modelo: **Standard (Imagen 4)** | **Pro (Nano Banana 2)** | **Cloudflare (Workers AI)**.
- Quando a imagem é salva no storage, o card mostra o botão **"Baixar imagem"**, que faz GET autenticado em `/api/llm/generated-image/{id}` e inicia o download.
- Se a thumbnail vier do histórico com `image_url` em path, o `ThumbnailCard` faz fetch com token para exibir a preview e permite download.

### Guia Viral de Produção (cenas)

- Nova coluna **"Preview"** na tabela (entre "O que mostrar (Prompt B-Roll)" e "Ação").
- Por linha: se existir preview gerada, mostra miniatura e botão **"Baixar"**; senão, "—" ou spinner durante a geração.
- Botão **"Gerar imagem"** na coluna Ação chama `POST /api/llm/generate-image` com o prompt da cena; a resposta é guardada em `kit.scene_previews[idx]` (persistido no sessionStorage com o kit).
- As previews ficam disponíveis ao voltar à página (dados do kit no sessionStorage).

### Payload do kit (`KitViralPayload`)

- `generated_image_download_url`: path para download da thumbnail quando salva no storage.
- `scene_previews`: `Array<{ image_url: string; download_url?: string } | null>` — índice = linha do Guia de Produção; `image_url` para exibir, `download_url` para o botão Baixar.

---

## Resumo

| Funcionalidade | Onde |
|----------------|------|
| Geração de imagem (prompt) | POST `/api/llm/generate-image` |
| Geração de imagem assíncrona | POST `/api/llm/generate-image-async` + GET `/api/llm/image-task-status/{task_id}` |
| Download de imagem salva | GET `/api/llm/generated-image/{image_id}` |
| Thumbnail tier Cloudflare | POST `/api/llm/generate-thumbnail` com `model_tier: "cloudflare"` |
| Thumbnail assíncrona | POST `/api/llm/generate-thumbnail-async` + GET `/api/llm/image-task-status/{task_id}`; ver **docs/IMAGE_ASYNC_FLOW.md** |
| Storage local | `GENERATED_IMAGES_STORAGE_PATH`; ficheiros em `{user_id}_{thumb\|scene}_{uuid}.jpg` |
| Previews das cenas | Coluna "Preview" no Guia de Produção; dados em `kit.scene_previews` |
