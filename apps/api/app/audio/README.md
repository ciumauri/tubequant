# Módulo de Áudio (TTS)

Geração de narração a partir de texto usando provedores externos (BYOK).

## Provedores

- **elevenlabs** — ElevenLabs API
- **aws_polly** — AWS Polly (boto3)
- **noiz_ai** — Noiz.ai API
- **melo_tts** — MeloTTS (local ou API REST)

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
