# Módulo de Áudio (TTS)

Geração de narração a partir de texto usando provedores externos (BYOK). Suporta fluxo **síncrono** (textos curtos) e **assíncrono** (textos longos, com barra de progresso).

## Provedores

- **elevenlabs** — ElevenLabs API
- **aws_polly** — AWS Polly (boto3)
- **noiz_ai** — Noiz.ai API
- **melo_tts** — MeloTTS (local ou API REST)

## Fluxo assíncrono (textos longos)

Para evitar timeout (ex.: 502) em narrações de 10–20 minutos:

1. **POST /api/audio/generate-narration-async** — recebe `{ text, project_id?, config_id? }`, cria uma `NarrationTask` e processa em background. Resposta imediata: `{ task_id, status_url }`.
2. **GET /api/audio/status/{task_id}** — polling para obter `status`, `progress` (0–100), `current_step` (ex.: "Gerando parte 2 de 5..."), `download_url` quando `completed`.
3. O worker em background usa **TextSplitterService** (quebra por sentenças, max 1500 caracteres), gera cada chunk, atualiza progresso e concatena os MP3 com ffmpeg.

## TextSplitterService

- **`app/audio/application/services/text_splitter_service.py`**
- `split_by_sentences(text, max_chars=1500)` — divide o texto em chunks respeitando pontuação (`.!?;`), sem cortar no meio de frases, para manter a entonação da narração.

## Modelo NarrationTask

- Tabela `narration_tasks`: `id`, `user_id`, `config_id`, `project_id`, `status` (pending | processing | completed | failed), `progress`, `total_chunks`, `current_step`, `result_path`, `error_message`, `created_at`, `updated_at`.
- Migration: `alembic/versions/038_narration_tasks.py`.

## Como adicionar um novo provider

1. Crie `app/audio/infrastructure/providers/novo_provider.py`
2. Implemente `IAudioProvider` (herde de `app.audio.domain.IAudioProvider`)
3. Implemente `generate_audio(text, credentials, settings, output_path) -> str`
4. Registre em `get_audio_providers()` em `providers/__init__.py`
5. Documente em `docs/AUDIO_MODULE.md`

## Configuração (HybridConfig)

O usuário configura em Configuração de Dados Híbridos:

```json
{
  "audio_api": {
    "enabled": true,
    "provider": "elevenlabs",
    "voice_id": "pNInz6obpg8ndEao7m8p",
    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    "provider_config": {
      "elevenlabs": {"api_key": "sk-..."},
      "aws_polly": {"access_key": "...", "secret_key": "...", "region": "us-east-1"},
      "noiz_ai": {"api_key": "..."},
      "melo_tts": {"api_url": "http://localhost:8080"}
    }
  }
}
```
