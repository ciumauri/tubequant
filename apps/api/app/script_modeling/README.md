# Script modeling (Map-Reduce 1:1)

Pipeline interno: segmenta transcrição com timestamps → LLM por janela → validação de densidade → montagem.

- **Meu Lançamento:** `POST /api/starter/content-plan/.../generate-scripts` com `reference_video_id` busca legendas via `youtube_transcript_api` e roda este pipeline automaticamente (fallback: geração clássica `generate_script_impl` se não houver legenda).
- **Endpoint extra:** `POST /api/script-modeling/mirror` (autenticado), para integrações.
- Vídeos muito longos geram muitas janelas LLM; se o request estourar timeout, o próximo passo é job assíncrono (Celery).
- **Idioma:** `normalize_mirror_locale()` — `pt*` → prompts PT-BR + `clean_pt_br`; `en*` → EN; `es*` → ES; ausente/outro → **en** (padrão internacional, não PT).
