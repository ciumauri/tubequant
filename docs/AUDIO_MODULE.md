# TubeQuant Audio — Módulo de Texto para Áudio (TTS)

Especificação do módulo de narração (text-to-speech) do TubeQuant. O usuário escolhe o provedor e cadastra suas próprias API keys (BYOK — Bring Your Own Key).

---

## 1. Visão Geral

| Aspecto | Descrição |
|---------|-----------|
| **Objetivo** | Converter roteiros de vídeo em áudio narrado usando provedores externos |
| **Provedores** | ElevenLabs, AWS Polly, Noiz.ai, MeloTTS |
| **Modelo** | BYOK — usuário cadastra API keys em Configuração de Dados Híbridos |
| **Arquitetura** | Domain + Application (Use Cases) + Infrastructure (Providers) |

---

## 2. Provedores Suportados

### 2.1 ElevenLabs

| Campo | Valor |
|------|-------|
| **Qualidade** | Premium (padrão ouro para naturalidade) |
| **Custo** | Pago por caractere |
| **API** | https://api.elevenlabs.io/v1/text-to-speech/{voice_id} |
| **Auth** | Header `xi-api-key` |
| **Modelo default** | `eleven_multilingual_v2` |
| **Docs** | https://elevenlabs.io/docs/api-reference/text-to-speech/convert |

**Credenciais:** `api_key`

### 2.2 AWS Polly

| Campo | Valor |
|------|-------|
| **Qualidade** | Boa (vozes neurais) |
| **Custo** | Baixo (Free Tier generoso) |
| **API** | boto3 `polly.synthesize_speech` |
| **Auth** | `access_key` + `secret_key` (IAM) |
| **Vozes PT-BR** | Camila, Vitória, Ricardo |
| **Docs** | https://docs.aws.amazon.com/polly/ |

**Credenciais:** `access_key`, `secret_key`, `region` (opcional, default `us-east-1`)

### 2.3 Noiz.ai

| Campo | Valor |
|------|-------|
| **Qualidade** | Alta (focada em creators) |
| **Custo** | Médio |
| **API** | https://noiz.ai/v1 (base) |
| **Auth** | Header `Authorization: <API_KEY>` |
| **Docs** | https://docs.noiz.ai/api-documentation |

**Credenciais:** `api_key`

**Nota:** Endpoint de TTS pode variar (ex.: `/tts`, `/generate`). Verificar docs noiz.ai para endpoint exato.

### 2.4 MeloTTS

| Campo | Valor |
|------|-------|
| **Qualidade** | Boa (open source, multilíngue) |
| **Custo** | Grátis (self-hosted) |
| **Modo 1** | Biblioteca Python local (`melo.api.TTS`) |
| **Modo 2** | API REST (MeloTTS_Server_Api ou similar) |
| **Idiomas** | EN, ES, FR, ZH, JP, KR, PT-BR |
| **Docs** | https://github.com/myshell-ai/MeloTTS |

**Credenciais:** 
- Local: nenhuma (usa `api_url` vazio)
- API REST: `api_url` (ex.: `http://localhost:8080`)

---

## 3. Estrutura de Pastas

```
app/
├── audio/
│   ├── __init__.py
│   ├── domain/
│   │   ├── __init__.py
│   │   └── audio_provider_interface.py   # IAudioProvider (contrato)
│   ├── application/
│   │   └── use_cases/
│   │       ├── __init__.py
│   │       └── generate_narration_use_case.py
│   └── infrastructure/
│       ├── __init__.py
│       └── providers/
│           ├── __init__.py
│           ├── elevenlabs_provider.py
│           ├── aws_polly_provider.py
│           ├── noiz_ai_provider.py
│           └── melo_tts_provider.py
├── api/
│   └── audio.py                          # Router /api/audio
└── utils/
    └── youtube_api.py                    # get_user_audio_config()
```

---

## 4. Armazenamento de Credenciais (BYOK)

Configuração em `HybridConfig.config_json`:

```json
{
  "audio_api": {
    "enabled": true,
    "provider": "elevenlabs",
    "voice_id": "pNInz6obpg8ndEao7m8p",
    "voice_settings": {
      "stability": 0.5,
      "similarity_boost": 0.75,
      "speed": 1.0
    },
    "provider_config": {
      "elevenlabs": {
        "api_key": "sk-..."
      },
      "aws_polly": {
        "access_key": "...",
        "secret_key": "...",
        "region": "us-east-1"
      },
      "noiz_ai": {
        "api_key": "..."
      },
      "melo_tts": {
        "api_url": "http://localhost:8080"
      }
    }
  }
}
```

- `provider`: `elevenlabs` | `aws_polly` | `noiz_ai` | `melo_tts`
- `provider_config`: credenciais por provedor (apenas o ativo é obrigatório)
- `voice_id`: ID da voz (específico por provedor)
- `voice_settings`: parâmetros opcionais (stability, speed, etc.)

---

## 5. Fluxo de Execução

1. **API** `POST /api/audio/generate-narration` recebe `{ text, project_id? }`
2. **Use Case** `GenerateNarrationUseCase.execute()`:
   - Obtém `audio_config` do usuário via `get_user_audio_config(db, user)`
   - Valida provider e credenciais
   - Gera `output_path` único (ex.: `storage/audio/narration_{uuid}.mp3`)
   - Chama provider correspondente
   - Retorna path do arquivo gerado
3. **Provider** (infra) faz chamada HTTP/API e grava o áudio em `output_path`

---

## 6. Interface IAudioProvider

Todo provider deve implementar:

```python
class IAudioProvider(ABC):
    @abstractmethod
    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio a partir do texto.
        Retorna o path absoluto do arquivo gerado.
        Levanta AudioProviderError em caso de falha.
        """
        pass
```

---

## 7. Endpoints da API

| Método | Path | Descrição |
|--------|------|-----------|
| POST | `/api/audio/generate-narration` | Gera narração a partir do texto |
| GET | `/api/audio/providers` | Lista provedores disponíveis |
| GET | `/api/audio/voices/{provider}` | Lista vozes do provedor (quando suportado) |

---

## 8. Como Adicionar um Novo Provider

1. Criar `app/audio/infrastructure/providers/novo_provider.py`
2. Implementar `IAudioProvider`
3. Registrar em `get_audio_providers()` no `__init__.py` dos providers
4. Adicionar seção em `provider_config` no HybridConfig
5. Documentar credenciais e endpoint neste arquivo

---

## 9. Testes

- `tests/test_audio_api.py` — endpoints com TestClient e mocks
- `tests/test_audio_use_cases.py` — GenerateNarrationUseCase com MockProvider
- `tests/test_audio_providers.py` — providers com patch em requests/boto3

---

## 10. Sincronização Áudio-Visual (Futuro)

O áudio gerado pode ser sincronizado com as cenas do Guia de Produção (Motor F). O tempo de cada segmento de áudio permite exibir thumbnails/cenas no momento exato da fala. Isso será implementado em fase posterior.
