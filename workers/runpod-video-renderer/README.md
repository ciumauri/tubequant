# TubeQuant — Worker de vídeo no RunPod (GPU)

Este diretório **completa** a integração que a API já tem (modo `runpod_pod` / webhook): é o processo que roda **dentro do Pod**, recebe o JSON, renderiza com **MoviePy + FFmpeg NVENC** e chama o **webhook** da tua API com URLs (presigned) dos MP4 no R2.

## O que serve

- **`POST /render`**: corpo igual ao que a API envia (`config`, `r2`, `tubequant_webhook_url`, `tubequant_user_id`, …).
- Resposta imediata **`202` / `{"status":"ACCEPTED"}`** (o TubeQuant trata isso como “job aceito”).
- Render em **background**; no fim → `POST` no `tubequant_webhook_url` com  
  `{"status":"COMPLETED","output":{"output_files":["https://..."]}}` ou `FAILED`.
- **`GET /health`**: health check.

## Build da imagem

Na **raiz do repo**:

```bash
docker build -f workers/runpod-video-renderer/Dockerfile -t SEU_REGISTRY/tubequant-runpod-video:latest .
docker push SEU_REGISTRY/tubequant-runpod-video:latest
```

Ou: `chmod +x workers/runpod-video-renderer/deploy.sh`, define `IMAGE=...` e executa o script.

## Template no RunPod

1. Console RunPod → **Templates** → **New Template**.
2. **Container image**: a imagem que fizeste push.
3. **Expose HTTP port** (ex.: **8000**) — obrigatório para o proxy `https://{pod_id}-8000.proxy.runpod.net`.
4. **GPU** conforme o plano (NVENC precisa de GPU NVIDIA no container).
5. Guarda o **Template ID** e cola no **Admin → Vídeo** (`RUNPOD_POD_TEMPLATE_ID`) ou no `.env`.

Na API, mantém alinhado:

- `RUNPOD_POD_HTTP_PORT=8000`
- `RUNPOD_POD_RENDER_PATH=/render`

## Imagens no JSON

- **`https://...`** — o worker faz GET direto (tem de ser **público** ou URL assinada).
- **Chave R2** (sem `http`) — o worker usa as credenciais `r2` do payload para `GetObject` (mesmo bucket que a API).

Caminhos tipo `/api/llm/generated-image/...` **não funcionam** aqui (exigem auth da API). Gera **URL pública ou presigned** antes de mandar para o RunPod.

## R2 e MP4 final

O worker **exige** `r2` no payload (como a API já envia) para **subir** o MP4 e devolver **link presigned** (7 dias) no webhook. Sem bucket/credenciais, o job falha com erro explícito.

## NVENC

Por padrão `TUBEQUANT_USE_NVENC=1` patcha o MoviePy para **`h264_nvenc`**. Se o ffmpeg do container não tiver NVENC, define `TUBEQUANT_USE_NVENC=0` no template (volta ao libx264 na CPU do container).

## Serverless RunPod

Este pacote foca no **Pod + HTTP**. Para **Serverless**, o handler costuma ser outro entrypoint (`runpod` SDK); podes reutilizar a mesma imagem mais tarde extraindo `run_render_and_webhook` para um `handler.py`.

---

Resumo: a implementação na **API + admin** faz a orquestração; **este worker** é a peça que faltava para o modo Pod **servir para algo** na prática.
