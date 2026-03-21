# Script modeling (Map-Reduce 1:1)

Pipeline interno: segmenta transcrição com timestamps → LLM por janela → validação de densidade → montagem.

- **Endpoint:** `POST /api/script-modeling/mirror` (autenticado).
- **UI:** não há colagem de JSON no produto. O fluxo correto no futuro é: obter transcrição **no servidor** a partir do vídeo de referência (ex. `video_id` do outlier) e chamar este pipeline em job assíncrono — nunca exigir que o usuário exporte Whisper manualmente.
