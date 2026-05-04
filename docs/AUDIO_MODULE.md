# TubeQuant Audio — Módulo de Texto para Áudio (TTS)

Especificação do módulo de narração (text-to-speech) do TubeQuant. O usuário escolhe o provedor e cadastra suas próprias API keys (BYOK — Bring Your Own Key).

---

## 1. Visão Geral

| Aspecto | Descrição |
|---------|-----------|
| **Objetivo** | Converter roteiros de vídeo em áudio narrado usando provedores externos |
| **Provedores** | ElevenLabs, AWS Polly, Noiz.ai, Kokoro (local) |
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

### 2.4 Kokoro (local, CPU/GPU)

| Campo | Valor |
|------|-------|
| **Qualidade** | Boa para o tamanho do modelo (~82M parâmetros) |
| **Custo** | Sem API — execução no servidor |
| **Runtime** | Biblioteca [hexgrad/kokoro](https://github.com/hexgrad/kokoro) (PyTorch) |
| **Requisitos** | `pip install kokoro soundfile`; no Linux/Docker, pacote **espeak-ng** (G2P / fallback). Para **inglês** (`lang_code` `a` ou `b`), Misaki usa spaCy: `pip install spacy` e `python -m spacy download en_core_web_sm` (a imagem API instala isto no build). Primeira geração pode demorar (download de pesos Kokoro, ex.: Hugging Face). |
| **Saída** | MP3 gerado no servidor (24 kHz → encode) |

**Credenciais:** opcional `device` (`cpu`, `cuda`, `mps`, …).

**Voz e idioma:** `voice_id` (nome da voz, ex.: `pf_dora`, `af_heart`) e `lang_code` em `voice_settings` (ex.: `p` PT-BR, `a` EN-US). O `lang_code` deve ser coerente com o pipeline Kokoro (ver README do projeto).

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
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── text_splitter_service.py  # Quebra texto por sentenças (max 1500 chars)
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
│           └── kokoro_provider.py
├── api/
│   └── audio.py                          # Router /api/audio
├── models/
│   └── narration_task.py                 # NarrationTask (tarefas assíncronas)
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
      "kokoro": {
        "device": "cpu"
      }
    }
  }
}
```

- `provider`: `elevenlabs` | `aws_polly` | `noiz_ai` | `kokoro`
- `provider_config`: credenciais por provedor (apenas o ativo é obrigatório)
- `voice_id`: ID da voz (específico por provedor)
- `voice_settings`: parâmetros opcionais (stability, speed, etc.)

---

## 5. Fluxo de Execução

### 5.1 Geração síncrona (texto curto)

1. **API** `POST /api/audio/generate-narration` recebe `{ text, project_id?, config_id? }`
2. **Use Case** `GenerateNarrationUseCase.execute()`:
   - Obtém credenciais via `AudioConfigService.get_user_audio_credentials(user_id, config_id)`
   - Divide o texto com **TextSplitterService.split_by_sentences(text, max_chars=1500)**
   - Gera um áudio por chunk (ou um único áudio se houver um chunk), concatena com ffmpeg se necessário
   - Retorna path do arquivo gerado
3. **Provider** (infra) faz chamada HTTP/API e grava o áudio em `output_path`

### 5.2 Geração assíncrona (texto longo, evita 502)

1. **API** `POST /api/audio/generate-narration-async` recebe `{ text, project_id?, config_id? }`
2. Cria registro em **NarrationTask** (status `pending`), enfileira worker em **BackgroundTasks** e responde imediatamente com `{ task_id, status_url }`.
3. **Worker** `_run_narration_background`:
   - Atualiza task para `processing`, usa **TextSplitterService.split_by_sentences(text, max_chars=1500)**
   - Para cada chunk: chama `GenerateNarrationUseCase.execute_single_chunk()`, grava áudio temporário, atualiza `progress` e `current_step` na task
   - Concatena os MP3 com ffmpeg, grava path em `result_path`, atualiza task para `completed` (ou `failed` em erro)
4. **Front-end** faz polling em **GET /api/audio/status/{task_id}** para exibir barra de progresso e, ao concluir, `download_url`.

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
| POST | `/api/audio/generate-narration` | Gera narração a partir do texto (síncrono) |
| POST | `/api/audio/generate-narration-async` | Dispara geração em background; retorna `task_id` e `status_url` |
| GET | `/api/audio/status/{task_id}` | Status da tarefa assíncrona (progress, current_step, download_url quando completed) |
| GET | `/api/audio/providers` | Lista provedores disponíveis |
| GET | `/api/audio/voices/{provider}` | Lista vozes do provedor (quando suportado) |
| GET | `/api/audio/download/{file_path:path}` | Download do arquivo de áudio gerado |

O fluxo assíncrono de **imagem/thumbnail** (BackgroundTasks + polling) segue o mesmo padrão; ver **docs/IMAGE_ASYNC_FLOW.md**.

---

## 8. TextSplitterService e NarrationTask

### TextSplitterService

Serviço de domínio para dividir textos longos em chunks sem cortar sentenças (mantém entonação do TTS).

- **Método:** `TextSplitterService.split_by_sentences(text: str, max_chars: int = 1500) -> list[str]`
- Quebra em fim de sentença (`.!?;`); se uma sentença exceder `max_chars`, quebra por vírgula ou por tamanho.
- Usado pelo use case síncrono e pelo worker assíncrono.

### NarrationTask (tarefas assíncronas)

- **Tabela:** `narration_tasks`
- **Campos:** `id`, `user_id`, `config_id`, `project_id`, `status`, `progress`, `total_chunks`, `current_step`, `result_path`, `error_message`, `created_at`, `updated_at`
- **Status:** `pending` → `processing` → `completed` ou `failed`
- Migration: `038_narration_tasks.py`

---

## 9. Como Adicionar um Novo Provider

1. Criar `app/audio/infrastructure/providers/novo_provider.py`
2. Implementar `IAudioProvider`
3. Registrar em `get_audio_providers()` no `__init__.py` dos providers
4. Adicionar seção em `provider_config` no HybridConfig
5. Documentar credenciais e endpoint neste arquivo

---

## 10. Testes

- `tests/test_audio_api.py` — endpoints com TestClient e mocks (generate-narration, generate-narration-async, status, test-audio, etc.)
- `tests/test_audio_use_cases.py` — GenerateNarrationUseCase e execute_single_chunk com MockProvider
- `tests/test_text_splitter_service.py` — TextSplitterService.split_by_sentences
- `tests/test_audio_providers.py` — providers com patch em requests/boto3

---

## 11. Sincronização Áudio-Visual (Futuro)

O áudio gerado pode ser sincronizado com as cenas do Guia de Produção (Motor F). O tempo de cada segmento de áudio permite exibir thumbnails/cenas no momento exato da fala. Isso será implementado em fase posterior.
