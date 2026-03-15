# Fluxo assíncrono de geração de imagem (thumbnail e cena)

Especificação do fluxo com **BackgroundTasks** para geração de thumbnail e de imagem (cena) em background, com polling de status e barra de progresso no frontend.

---

## 1. Visão geral

| Aspecto | Descrição |
|---------|-----------|
| **Objetivo** | Evitar timeouts (502) em gerações longas; retorno imediato com `task_id` e polling em endpoint de status |
| **Tipos** | `thumbnail` (Motor E: Gemini Pro / Cloudflare) e `image` (cena via Cloudflare Worker) |
| **Modelo** | `ImageGenerationTask` em `image_generation_tasks`; status: `pending` → `processing` → `completed` ou `failed` |
| **Frontend** | Kit Viral usa `generateThumbnailAsync` + polling em `getImageTaskStatus`; exibe barra de progresso e `current_step` |

---

## 2. Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| **POST** | `/api/llm/generate-thumbnail-async` | Dispara geração de thumbnail em background. Body igual a `ThumbnailGenerateRequest` (sem `concept_only=true`). Retorna `{ task_id, status_url }`. |
| **POST** | `/api/llm/generate-image-async` | Dispara geração de imagem (cena) em background. Body: `{ prompt, model?, aspect_ratio?, project_id? }`. Retorna `{ task_id, status_url }`. |
| **GET** | `/api/llm/image-task-status/{task_id}` | Polling do status da tarefa. Retorna `status`, `progress` (0–100), `current_step`, e ao concluir: `result_image_url`, `result_download_url`, `result_metadata` (thumbnail: `prompt_used`, `thumbnail_text`, `model_used`, etc.) ou `error_message` se `failed`. |

Os endpoints síncronos **POST** `/api/llm/generate-thumbnail` e **POST** `/api/llm/generate-image` continuam disponíveis.

---

## 3. Backend

### 3.1 Modelo e migration

- **Tabela:** `image_generation_tasks`
- **Campos:** `id`, `user_id`, `task_type` (`thumbnail` | `image`), `status`, `progress`, `current_step`, `result_image_url`, `result_download_url`, `result_metadata` (JSON), `error_message`, `created_at`, `updated_at`
- **Migration:** `alembic/versions/039_image_generation_tasks.py`

### 3.2 Workers

- **`_run_thumbnail_background(task_id, user_id, request_data_dict)`**  
  Abre sessão própria, carrega tarefa e usuário, chama `_execute_generate_thumbnail(db, user, ThumbnailGenerateRequest(**request_data_dict))` e atualiza a tarefa com resultado ou `error_message`.

- **`_run_image_background(task_id, user_id, request_data_dict)`**  
  Chama `_execute_generate_image(user_id, GenerateImageRequest(**request_data_dict))` e atualiza a tarefa.

### 3.3 Lógica compartilhada

- **`_execute_generate_thumbnail(db, user, request_data)`** — usada pelo endpoint síncrono e pelo worker; levanta `HTTPException` ou `ImageGenerationError`.
- **`_execute_generate_image(user_id, request_data)`** — usada pelo endpoint síncrono e pelo worker; levanta `HTTPException`.

---

## 4. Frontend

### 4.1 API (starter.ts)

- **`generateThumbnailAsync(params)`** — POST em `/api/llm/generate-thumbnail-async`; retorna `{ task_id, status_url }`.
- **`getImageTaskStatus(taskId)`** — GET em `/api/llm/image-task-status/{task_id}`; retorna `ImageTaskStatusResponse`.

### 4.2 Kit Viral

- Botão **“Gerar thumbnail”** chama `generateThumbnailAsync`, depois faz polling em `getImageTaskStatus` a cada 1,5 s.
- Enquanto `generatingThumbnail && thumbnailProgress`: exibe `<Progress>` e `current_step` (“Na fila…”, “Gerando thumbnail…”, “Concluído”).
- Ao `status === 'completed'`: atualiza o kit com `result_image_url`, `result_download_url` e metadados; atualiza histórico de thumbnails e exibe toast de sucesso.
- Ao `status === 'failed'`: exibe `error_message` em toast.

---

## 5. Resumo

| Item | Onde |
|------|------|
| Modelo | `app/models/image_generation_task.py` — `ImageGenerationTask` |
| Migration | `039_image_generation_tasks.py` |
| Endpoints async | `app/api/llm.py`: `generate_thumbnail_async`, `generate_image_async`, `get_image_task_status` |
| Workers | `_run_thumbnail_background`, `_run_image_background` em `llm.py` |
| Frontend | `lib/api/starter.ts`: `generateThumbnailAsync`, `getImageTaskStatus`; Kit Viral: polling e barra de progresso |

Ref.: **docs/MOTOR_E_THUMBNAIL_HYBRID.md** (Motor E), **docs/CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md** (Cloudflare Worker e storage).
