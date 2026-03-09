# Suno API — fluxo e limites (docs.sunoapi.org)

Resumo do que a [documentação Suno](https://docs.sunoapi.org/) oferece e como o TubeQuant usa **Upload + Cover** para remix a partir de um MP3.

---

## O que a Suno API oferece

| Recurso | Descrição |
|--------|-----------|
| **Generate Music** | Gerar música a partir de texto (prompt + style + title). |
| **Upload and Cover Audio** | Enviar um áudio (MP3/WAV) e transformar no mesmo estilo mantendo a melodia — **é o que usamos para Remix**. |
| **Upload and Extend** | Enviar áudio e estender com mais conteúdo. |
| **Extend Music** | Estender uma faixa já gerada. |
| **Add Instrumental / Add Vocals** | Adicionar instrumental ou vocais a uma faixa. |
| **Generate Music Cover** | Fazer cover a partir de uma URL de áudio (outro endpoint). |
| **File Upload API** | Upload de ficheiro: Base64, **File Stream** (multipart), ou URL. |

Base URL da API de música: `https://api.sunoapi.org`  
Upload de ficheiros (stream): `https://sunoapiorg.redpandaai.co` (ver [File Stream Upload](https://docs.sunoapi.org/file-upload-api/upload-file-stream)).

---

## Fluxo Remix (Cover) no TubeQuant

1. **Upload do áudio**  
   - Front envia o MP3 para `POST /api/music/upload-audio`.  
   - A API envia o ficheiro para a Suno via **File Stream Upload** (`sunoapiorg.redpandaai.co/api/file-stream-upload`).  
   - Resposta: `upload_url` (URL pública do ficheiro, ex.: `https://tempfile.redpandaai.co/...`).

2. **Criar tarefa de cover**  
   - Front chama `POST /api/music/generate-remix` com `upload_url`, `remix_preset`, `title`, `model`, etc.  
   - A API chama a Suno em `POST https://api.sunoapi.org/api/v1/generate/upload-cover` com:
     - `uploadUrl`: URL obtida no passo 1
     - `customMode`: true
     - `instrumental`: true
     - `style`: prompt do preset (ex.: mandelao_808 → "brazilian funk, heavy sub-bass, ...")
     - `title`: até 80 chars (V4) ou 100 (V4_5+)
     - `model`: V4, V4_5, V4_5PLUS, V4_5ALL, V5
     - `audioWeight`: 0–1 (influência do áudio original)
     - `callBackUrl`: URL para a Suno notificar quando terminar (opcional; pode usar só polling)

3. **Obter resultado**  
   - **Polling:** `GET /api/music/generate/record-info?taskId=...` (ou endpoint Suno equivalente).  
   - **Callback:** Se `SUNO_CALLBACK_URL` for uma URL real, a Suno envia POST quando o áudio estiver pronto.  
   - Se não tiver callback configurado, use `wait: true` no `generate-remix` ou poll em `record-info`.

---

## Limites importantes (Upload and Cover)

| Item | Limite |
|------|--------|
| **Duração do áudio** | Até **8 minutos** (V4, V4_5, V4_5PLUS, V5). **V4_5ALL: máx. 1 minuto.** |
| **Style (V4)** | Máx. **200 caracteres**. |
| **Style (V4_5, V4_5PLUS, V4_5ALL, V5)** | Máx. **1000 caracteres**. |
| **Title (V4 e V4_5ALL)** | Máx. **80 caracteres**. |
| **Title (V4_5, V4_5PLUS, V5)** | Máx. **100 caracteres**. |
| **uploadUrl** | Deve ser uma URL **pública** acessível pelos servidores da Suno (ex.: a `downloadUrl` devolvida pelo File Stream Upload). |

O TubeQuant já trunca `style` e `title` conforme o modelo. Se o preset gerar um style muito longo, ele é cortado a 200 (V4) ou 1000 (V4_5+).

---

## Por que o cover pode falhar (falha no dashboard Suno)

1. **uploadUrl inválido ou inacessível**  
   A URL do passo 1 tem de ser pública. Se expirar (ex.: ficheiros temporários 3 dias) ou der 403/404, a Suno marca a tarefa como falha.

2. **Style/title fora do limite**  
   Resposta típica da API: `code` 400/413 e `msg` indicando tema ou prompt longo. Garantir truncagem no cliente (já feito no TubeQuant).

3. **Créditos**  
   `code` 429 = créditos insuficientes. Ver saldo no [dashboard Suno](https://sunoapi.org).

4. **callBackUrl**  
   Se for `https://example.com/suno-callback`, a Suno ainda processa; ao fazer POST no callback pode falhar, mas o resultado pode ser obtido por **polling** em `record-info`. Para receber notificações reais, configure `SUNO_CALLBACK_URL` no `.env` com uma URL que aceite POST (ex.: endpoint do seu backend).

5. **Modelo V4_5ALL**  
   Com este modelo, o áudio enviado não pode passar de **1 minuto**; caso contrário a tarefa pode falhar.

---

## BYOK Suno (chave do usuário)

O usuário pode usar a **própria chave da API Suno** (BYOK — Bring Your Own Key) em vez da chave do servidor.

- **Onde configurar:** **Configurações** → **Configuração de Dados Híbridos**. Na seção **Suno API (BYOK)**:
  - Ative o switch "Habilitar Suno API (BYOK)".
  - Cole a chave da API (ex.: `sk-...`) no campo "Chave da API Suno".
- **Comportamento:** Quando habilitado, o backend usa `get_user_suno_api_key()` (armazenado em `HybridConfig.config_json.suno_api`) para todas as chamadas de Music Studio e Remix (upload-audio, generate-remix, etc.). Se o usuário não tiver configurado ou desativar, a API usa a variável de ambiente `SUNO_API_KEY` do servidor.
- **Backend:** `app/utils/youtube_api.py` → `get_user_suno_api_key(db, user)`; `app/api/music.py` → `_suno_api_key(db, current_user)`.

---

## Variáveis de ambiente

```env
SUNO_API_KEY=your_api_key
# Opcional: URL que a Suno chama quando o cover termina. Se vazio/example.com, use polling.
SUNO_CALLBACK_URL=https://sua-api.com/webhooks/suno
```

`SUNO_API_KEY` é usada como fallback quando o usuário não configurou BYOK Suno nas configurações.

---

## Referências

- [Upload and Cover Audio](https://docs.sunoapi.org/suno-api/upload-and-cover-audio)
- [Upload and Cover Callbacks](https://docs.sunoapi.org/suno-api/upload-and-cover-audio-callbacks)
- [File Stream Upload](https://docs.sunoapi.org/file-upload-api/upload-file-stream)
