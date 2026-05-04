# Checklist de Blindagem e Deploy (v1.0 Beta)

Documentação das medidas de segurança, monitoramento e UX que separam um projeto de final de semana de um SaaS profissional.

---

## 1. Higiene das Chaves (Security First)

### Regras

- **Nenhuma API key** (Gemini, OpenAI, Groq, YouTube) deve estar em hardcode no código.
- Chaves de serviço vêm estritamente de **variáveis de ambiente** via `app/core/config.py` (pydantic-settings): `YOUTUBE_API_KEY`, `NANO_BANANA_API_KEY`, `ENCRYPTION_KEY`, etc.
- Chaves BYOK (Bring Your Own Key) do usuário são **criptografadas** com Fernet e armazenadas no banco; uso sempre via `app/services/hybrid_llm_service.py`.

### Onde verificar

- `app/core/config.py` — docstring e campos: tudo via env.
- `app/services/` — nenhum literal do tipo `"AIza..."` ou similar; chaves recebidas por parâmetro ou `settings.xxx`.

### Log de falha BYOK

Quando a descriptografia da chave do usuário falha (ex.: `ENCRYPTION_KEY` rotacionada):

- `decrypt_api_key`: log de erro com `exc_info=True` e mensagem clara.
- `get_user_api_key`: log com `user_id` e `config_id` para suporte.
- `_get_all_full_configs`: log de warning por config cuja descriptografia falhou (config é ignorada).

---

## 2. Validação do Fallback de Imagem (Motor E)

### Objetivo

Saber se o Imagen 4 está falhando com frequência para os usuários (quota, plano, região, etc.).

### Implementação

- **`image_service.py`**: quando `_generate_via_imagen` falha e o sistema aciona `generate_image_via_gemini` (fallback para Nano Banana 2), é registrado um **log de warning** com a causa.
- **ThumbnailHistory**: coluna **`real_model_used`** (nullable). Quando a geração usou fallback, `model_used` fica como `"Nano Banana 2 (Fallback)"` e `real_model_used` = `"Nano Banana 2"`. Consultas nessa coluna permitem medir o volume de fallbacks.

### Migração

- `alembic/versions/033_thumbnail_history_real_model_used.py` — adiciona a coluna `real_model_used`.

---

## 3. Filtro Anti-Abuso (Rate Limiting)

### Objetivo

Mesmo com BYOK, evitar que um script malicioso sature o servidor com requisições em loop.

### Implementação

- **Arquivo:** `app/api/rate_limit.py`
- **Dependency:** `rate_limit_generation(request)` — limita a **10 gerações por minuto por IP** (janela de 60 segundos).
- **Redis:** com `REDIS_URL` e `ENABLE_REDIS=true`, o contador é **partilhado entre réplicas** (sorted set por IP). Sem Redis, cada processo usa memória local.
- **IP:** obtido de `request.client.host` ou do primeiro valor de `X-Forwarded-For` quando atrás de proxy.
- **Resposta ao exceder:** HTTP 429 com mensagem amigável: *"O motor está superaquecido! Tente novamente em cerca de 1 minuto."*

### Endpoints protegidos

- `POST /api/llm/generate-script`
- `POST /api/llm/generate-visual-script`
- `POST /api/llm/generate-thumbnail`

---

## 4. UX de Erro Amigável (The Game)

### Objetivo

Evitar expor "ClientError 429" ou mensagens técnicas; usar linguagem clara e orientação de próximo passo.

### Geração de imagem (thumbnail)

- **429 / rate limit / quota / resource_exhausted:**  
  *"O motor de imagem está superaquecido! Tente novamente em 30 segundos ou verifique sua cota na Google AI Studio."*
- **Rate limiter (por IP):**  
  *"O motor está superaquecido! Tente novamente em cerca de 1 minuto."*

### Onde

- `app/api/llm.py`: tratamento de `ImageGenerationError` e exceções genéricas na rota de thumbnail.
- `app/api/rate_limit.py`: mensagem do HTTP 429 do rate limiter.

---

## 5. Card de Thumbnail (Frontend)

### Componente

- **Arquivo:** `apps/web/components/dashboard/thumbnail-card.tsx`
- **Uso:** Central do Kit Viral (e onde mais for exibida a preview da thumbnail).

### Comportamento

- **Skeleton:** fundo `#0f172a` (slate-950) enquanto o kit está carregando.
- **Estado "Gerando":** overlay com barra de scan animada e texto *"Aplicando regras 'The Game'..."* para manter o usuário engajado durante os 5–10 s da API.
- **Sucesso:** toast *"Thumbnail viralizada com sucesso! 🚀"* (em `kit-viral-dashboard.tsx`).
- **Botão Baixar PNG:** download da imagem (data URL ou URL normal) como `.png`.
- **Botão REGENERAR VIRAL:** nova geração.

### Tailwind

- Animação `animate-thumb-scan` definida em `tailwind.config.ts` (keyframes `thumb-scan`).

---

## Estrutura do Motor Tube Quant (resumo)

| Módulo           | Função "The Game"                          | Status   |
|------------------|--------------------------------------------|----------|
| Motor C (Copy)   | Roteiros de alta retenção (zero enrolação) | Pronto   |
| Motor E (Visual) | Thumbs com Typography Integration + Fallback | Pronto |
| BYOK Manager     | Gerenciamento seguro de chaves do usuário  | Pronto   |
| CTR Advisor      | Sugestão de gatilhos de 3–4 palavras       | Pronto   |
| Blindagem        | Chaves, rate limit, erros amigáveis, monitoramento de fallback | Pronto   |

---

## 6. Deploy em produção (API)

Variáveis essenciais (ver também `apps/api/.env.example`):

| Variável | Notas |
|----------|--------|
| `ENVIRONMENT` | `production` ativa validação na subida: `SECRET_KEY` forte, `ENCRYPTION_KEY`, CORS não só localhost, Postgres (não SQLite). |
| `REDIS_URL` + `ENABLE_REDIS` | Redis para rate limit **global por IP** nas gerações LLM (`app/api/rate_limit.py`). Sem Redis, cada réplica mantém o seu contador em memória. |
| `TRUSTED_HOSTS` | Lista separada por vírgulas para `TrustedHostMiddleware` (ex.: `api.exemplo.com,.exemplo.com`). Vazio = desligado. |
| `EXPOSE_API_DOCS` | `false` remove `/openapi.json`, `/docs` e `/redoc`. |
| `ENABLE_SECURITY_HEADERS` | Cabeçalhos `X-Content-Type-Options`, `X-Frame-Options`, etc. |

Frontend (`apps/web/next.config.js`): cabeçalhos de segurança básicos em todas as rotas.

---

## Referências

- `app/core/config.py` — configuração e env.
- `app/services/hybrid_llm_service.py` — BYOK e logs de descriptografia.
- `app/services/image_service.py` — fallback Imagen 4 → Gemini e log.
- `app/api/rate_limit.py` — rate limiter por IP (Redis opcional).
- `app/core/production_validation.py` — falha na subida se `ENVIRONMENT=production` com segredos fracos.
- `app/api/llm.py` — endpoints de geração e mensagens de erro.
- `docs/MOTOR_E_THUMBNAIL_HYBRID.md` — detalhes do Motor E.
