# Fornecedor Meta AI (Playwright) — desenho para implementação desacoplada

Este documento define **como** integrar geração de imagem/vídeo via **meta.ai** usando **Playwright**, de forma **opcional** e **fácil de remover**. Os ficheiros em `services/extensions/` servem **apenas como referência de UI** (selectors, ordem de passos, timeouts); **não** entram no runtime da aplicação.

---

## 1. Contexto e expectativas

- Hoje o Meta AI pode estar **acessível sem custo direto** na API web; isso pode **mudar** (modelo semelhante a outros produtos que passaram a planos pagos ou restritos).
- O objectivo é **aproveitar enquanto for viável**; quando deixar de funcionar ou deixar de fazer sentido, a remoção deve ser **mecânica** (apagar módulo + flags + rotas opcionais), **sem** refactors grandes no núcleo.
- A automação de interfaces pode **violentar os Termos de Serviço** da Meta. A decisão de uso é **da equipa/produto**; este doc é só técnico.

---

## 2. Princípio: desacoplamento total

| Regra | Significado |
|--------|-------------|
| **Nenhum import** de `meta_ai_*` em domínio, modelos SQLAlchemy centrais ou workers genéricos **sem** passar por uma interface estável. |
| **Feature desligada por defeito** se faltar config (env/BD). Comportamento = “fornecedor indisponível”, não erro fatal. |
| **Um único pacote** (ou módulo) isolado, por exemplo `app/integrations/meta_ai_playwright/` (nome ajustável), com **toda** a lógica Playwright + ficheiros auxiliares. |
| **Entrada/saída** apenas via **DTOs simples** (dataclasses/Pydantic) e **callbacks** ou **ports** para gravar bytes no storage (R2), **sem** o integrador conhecer detalhes do Meta. |
| **Referência UI** continua em `services/extensions/` (somente leitura); **não** copiar binários CRX para produção nem depender do código minificado em runtime. |

---

## 3. Arquitetura em camadas

```
┌─────────────────────────────────────────────────────────────┐
│  Casos de uso / API / Workers (Tubequant)                  │
│  Conhecem apenas: MetaAiGenerationPort (interface)         │
└───────────────────────────┬───────────────────────────────┘
                            │ injecção / factory
┌───────────────────────────▼───────────────────────────────┐
│  MetaAiGenerationPort (ABC ou Protocol)                     │
│  - disponivel() -> bool                                     │
│  - gerar_imagem(...) -> ResultadoMetaAi                     │
│  - gerar_video(...) -> ResultadoMetaAi                     │
└───────────────────────────┬───────────────────────────────┘
                            │ implementa
┌───────────────────────────▼───────────────────────────────┐
│  MetaAiPlaywrightAdapter (implementação concreta)           │
│  - Playwright async, storage_state, timeouts                │
│  - Chama MetaStorageSink para persistir ficheiros           │
└───────────────────────────┬───────────────────────────────┘
                            │
┌───────────────────────────▼───────────────────────────────┐
│  MetaStorageSink (Protocol)                                 │
│  save_image(bytes, meta) -> id/url                           │
│  save_video(path|bytes, meta) -> id/url                      │
│  → implementação fina: wrappers para                         │
│    save_generated_image / save_generated_video_from_path     │
│    (já existentes no projeto)                               │
└─────────────────────────────────────────────────────────────┘
```

- O **worker ou endpoint** com sessão de BD deve usar **`get_meta_ai_generation_port(db=session)`** para aplicar overrides do admin (`platform_settings`); sem `db`, usam-se só `Settings` / `.env`. Devolve **`NullMetaAiAdapter`** quando a feature está off / sem `storage_state`, ou **`MetaAiPlaywrightAdapter`** quando configurado (imagem e vídeo).
- **Nunca** instanciar Playwright em ficheiros que não sejam o adapter.

---

## 4. Contrato sugerido (especificação, não código obrigatório)

### 4.1 Port de geração

- `disponivel() -> bool`  
  Verifica flag global + existência de `META_AI_STORAGE_STATE_PATH` (ou equivalente) + binário Playwright OK.

- `gerar_imagem(prompt, *, aspect_ratio, reference_paths, timeout_s, user_id, project_id) -> ResultadoMetaAi` — `user_id` obrigatório para gravar no storage.  
- `gerar_video(...)` — modo **Video** na UI; obtém URL do tile (`data-video-url` / `<video src>`), fecha o browser, faz **download HTTP em streaming** para ficheiro temporário e delega ao sink (`save_video_path` → storage). Timeouts alinhados ao adapter (até 1200 s clamp). Códigos de erro típicos: `meta_ai_video_timeout_or_ui_changed`, `meta_ai_video_download_failed`, `meta_ai_login_required`.

**`ResultadoMetaAi`** (campos mínimos):

- `ok: bool`
- `erro_codigo: str | None` (ex.: `login_required`, `timeout`, `policy`, `ui_changed`)
- `storage_id: str | None` (id devolvido pelo sink após upload)
- `url_publica: str | None` (se o vosso modelo expuser URL assinada)
- `metadados: dict` (opcional: duração, resolução, se conhecido)

### 4.2 Port de persistência (`MetaStorageSink`)

- Abstrai R2/filesystem. A implementação Tubequant chama os serviços **já existentes** (`generated_image_storage`, `generated_video_storage`), recebendo `user_id` / `project_id` do contexto da requisição ou da task.

Assim, se amanhã o Meta deixar de existir, **remove-se o adapter** e o sink continua a servir outras fontes.

---

## 5. Configuração (tudo opcional)

Sugestão de variáveis (nomes podem ser alinhados ao padrão do repo):

| Variável | Papel |
|----------|--------|
| `META_AI_PLAYWRIGHT_ENABLED` | `0`/`1` — master switch |
| `META_AI_STORAGE_STATE_PATH` | Caminho para JSON de sessão Playwright (cookies Meta), **fora do git**, volume em Docker |
| `META_AI_HEADLESS` | `1` em servidor (default); `0` só para debug local |
| `META_AI_BASE_URL` | Default `https://www.meta.ai/create` (ajustar se a UI mudar) |
| `META_AI_CELERY_QUEUE` | Nome da fila Redis (default `meta_ai`); alinhar com `-Q` do worker |
| `META_AI_*_TIME_LIMIT_SECONDS` | Soft/hard por tarefa no worker Celery (imagem vs vídeo); ver `config.py` |
| `META_AI_WORKER_MEM_LIMIT` | Limite Docker do serviço `meta_ai_worker` (ex. `3072m`) |
| `META_AI_MAX_CONCURRENT` | Idealmente `1` por worker (o compose usa `--concurrency=1`) |
| `META_AI_IMAGE_SINGLE_SUFFIX` | Texto **opcional** anexado ao prompt de imagem (default em `config.py`: vazio). A Meta costuma mostrar ~4 miniaturas; o adaptador acrescenta sempre uma instrução explícita de proporção (16:9 / 9:16 / 1:1) em inglês além do selector da UI. O TubeQuant grava **uma** imagem (ver `META_AI_IMAGE_BATCH_PICK`). |
| `META_AI_ASPECT_RATIO_SETTLE_S` | Segundos após escolher a proporção na UI antes do compositor (default `0.85`; útil em lote). |
| `META_AI_TRY_UI_SINGLE_IMAGE` | `1` (default): tenta seleccionar rádio/opção «1» na UI se existir. `0` desliga. |
| `META_AI_VIDEO_DEBOUNCE_S` | Segundos de pausa e re-leitura do tile após aparecer URL nova (default `1.15`; `0` desliga). |
| `META_AI_VIDEO_MIN_NETWORK_S` | Mínimo de espera antes de usar fallback por resposta HTTP `.mp4` (default `55`). |
| `META_AI_IMAGE_BATCH_PICK` | `first` ou `last` — qual miniatura do lote Meta (~4 imagens) gravar, após ordenar por posição na grelha (y, x). Default **`first`** (esquerda / variação principal). Use `last` para a extremidade oposta. Só se usa `img[data-testid="generated-image"]` (sem fallback em qualquer `<img>` grande da página). |
| `META_AI_IMAGE_BATCH_SETTLE_S` | Segundos a aguardar antes de re-ler o lote de miniaturas (default `0.9`). |
| `platform_settings` | Chaves `meta_ai_playwright_enabled` e `meta_ai_storage_state_path` — gravadas pelo **Admin → Vídeo**; quando preenchidas, **prevalecem** sobre `.env` na resolução via `get_meta_ai_generation_port(db=…)` (API e `meta_ai_worker`). |

**Docker (dev):** o `docker-compose` monta `./apps/api:/app`. Se os browsers Playwright estivessem em `/app/.cache/ms-playwright`, o bind mount **substituía** essa árvore e o worker via `Executable doesn't exist … chromium_headless_shell`. A imagem usa `PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright` (fora de `/app`). Reconstrua a imagem após mudar a versão do pacote `playwright` em `requirements.txt` (`docker compose build --no-cache` no serviço da API / workers).

**Desligar o sistema:** desactivar no admin e/ou `META_AI_PLAYWRIGHT_ENABLED=0` (e caminho vazio ou ficheiro inexistente) → factory devolve no-op ou erro documentado.

### 5.1 Admin (UI) e API

- Página **Dashboard → Admin vídeo**: bloco «Meta AI (Playwright)» — toggle, caminho `storage_state`, indicação se o ficheiro existe, fila Celery e leitura de `headless` / `base_url` (.env).
- Endpoints (só **ADMIN**): `GET` / `PUT /api/admin/meta-ai-playwright` — corpo PUT: `{ "meta_ai_playwright_enabled": bool, "meta_ai_storage_state_path": string }`; caminho vazio remove o override do path na BD (volta ao `.env`).

### 5.2 Rotação de sessão (`storage_state`)

1. Em máquina com browser (pode ser local): login em [meta.ai](https://www.meta.ai) com a conta que o produto aceita usar.  
2. Com Playwright, exportar `storage_state` para JSON — o mesmo formato que o worker espera em `new_context(storage_state=...)`.  
   - **Na raiz do clone:** `make meta-ai-login` (primeira vez: `make meta-ai-playwright-install`) — abre o Chromium ligado a esse terminal; por defeito grava em `apps/api/meta_ai/meta_ai_session.json` (o mesmo sítio que a API quando não há `META_AI_STORAGE_STATE_PATH`). Após login na página de criar, ENTER no terminal confirma; o script recarrega e valida o compositor antes de gravar. Se gravar cedo demais, use `make meta-ai-login META_AI_AUTO=1`. Outro caminho: `make meta-ai-login META_AI_EXPORT_FILE=caminho/outro.json`.  
   - Ou: `python apps/api/scripts/export_meta_ai_playwright_session.py` — **argumentos de caminho relativos são relativos a `apps/api`** (ex. `meta_ai/meta_ai_session.json`), não ao directório de trabalho actual na raiz do monorepo.  
   - Ou caminho absoluto a partir de `apps/api`: `python scripts/export_meta_ai_playwright_session.py /caminho/meta_storage.json` (abre Chromium; login; ENTER no terminal).  
   - Alternativa: `playwright codegen` ou script próprio.  
3. Copiar o ficheiro para o servidor (volume Docker só de leitura recomendado) e apontar o caminho no admin ou em `META_AI_STORAGE_STATE_PATH`, **ou** usar **Admin → Vídeo → Meta AI → «Enviar storage_state.json»** (grava no caminho efectivo da API/worker).  
   - **Docker:** API e `meta_ai_worker` montam `./apps/api` em `/app`. Se no Admin estiver um path absoluto do **host** (ex. `/home/…/apps/api/meta_ai/…`), o worker remapeia automaticamente para `/app/meta_ai/…` quando o ficheiro existir só aí. Preferível: **caminho vazio** no Admin (usa o default dentro de `/app`) ou explícito `/app/meta_ai/meta_ai_session.json`.  
4. Monitorizar logs: `erro_codigo=meta_ai_login_required` indica sessão em falta, expirada ou UI alterada; repetir o passo 1–3.  
5. Não commitar o JSON no git; tratar como segredo operacional (cookies de sessão).

---

## 6. Fluxo de implementação Playwright (resumo)

1. **Sessão**  
   - Documentar procedimento manual: login em browser, exportar `storage_state` (Playwright) para o path configurado.  
   - Renovar quando a sessão expirar (monitorizar `login_required`).

2. **Navegação**  
   - Abrir URL de criação; esperar o compositor (`data-testid="composer-input"` — hoje textarea **e** Lexical `contenteditable`; o adapter prioriza o `contenteditable`).

3. **Modo imagem vs vídeo**  
   - Replicar cliques nos `select-trigger` / `listbox` / `option` como no `flowContentScript.js` (Image/Video + aspect ratio).  
   - **Animar frame:** `POST /api/meta-ai/kit/generate-video` com `source_image_id` (imagem já no storage); o worker anexa o ficheiro no modo Video e não força o segundo selector de proporção (o vídeo herda o aspecto da imagem, ex. 16:9).

4. **Prompt e referências**  
   - Preencher textarea (property descriptor `value` + evento `input`, como na extensão).  
   - Referências: `input[type="file"][multiple].hidden` + `DataTransfer` se necessário.

5. **Submissão**  
   - Enter no composer ou botão de envio; tratar filas cheias / erros de política (toasts XPath na extensão são pistas para mensagens na UI).

6. **Espera e captura**  
   - Imagem: snapshot dos `src` **antes** do envio; após o lote novo, esperar o settle (~1s), re-ler as `img[data-testid="generated-image"]` novas (ordenadas por posição) e gravar **uma** variação — por defeito a **primeira** da grelha (`META_AI_IMAGE_BATCH_PICK=first`).  
   - Vídeo: snapshot **antes** do envio (lista ordenada de URLs por tile, path canónico sem query); após gerar, comparar listas para detectar **prepend**, **append** ou **substituição in-place** (função ``_diff_pick_new_video_url``); **debounce** (re-leitura); rede `.mp4` só após `META_AI_VIDEO_MIN_NETWORK_S`. Worker: lock Redis + `worker_prefetch_multiplier=1`.  
   - Fallback geral: preferir interceptar **responses** de rede quando possível.  
   - Gravar em ficheiro temporário com **streaming**.

7. **Persistência**  
   - Chamar `MetaStorageSink` → R2/local como hoje.

8. **Timeouts**  
   - Alinhar ordens de grandeza com a extensão (ex.: stalls mais longos para vídeo que para imagem).

---

## 7. O que **não** fazer (para manter remoção simples)

- Não adicionar colunas obrigatórias na BD “só para Meta” sem default; se precisarem de telemetria, tabela **opcional** ou JSON em `platform_settings`.
- Não acoplar o motor de vídeo JSON (`VIDEO_GENERATION_JSON`) a Meta no schema: no máximo um campo opcional `media_provider: "meta_ai" | "default"` com default `default`.
- Não importar Playwright no `main` da API para todos os workers; apenas no processo/worker que executa esse adapter.
- Não tratar falhas Meta como falha global do pipeline: falhar **só** essa etapa e permitir fallback (outro LLM/stock) se o produto quiser.

---

## 8. Fases de entrega sugeridas

| Fase | Entrega |
|------|---------|
| **0** | **Feito:** pacote `app/integrations/meta_ai_playwright/` — `MetaAiGenerationPort`, `NullMetaAiAdapter`, `get_meta_ai_generation_port()`, `ResultadoMetaAi`, `MetaStorageSink` (Protocol), settings `meta_ai_playwright_enabled` / `meta_ai_storage_state_path`, testes `tests/test_meta_ai_playwright_factory.py`. |
| **1** | **Feito:** `MetaAiPlaywrightAdapter` + `TubequantMetaStorageSink` (`save_generated_image` async via `to_thread`); modo Image, aspect ratio mapeado (16:9→Landscape, etc.), sem `reference_paths`. Settings: `meta_ai_headless`, `meta_ai_base_url`. |
| **2** | **Feito:** vídeo — modo Video, espera `div[data-testid="generated-video"]`, download streaming (httpx) para `.mp4` temporário, `save_video_path` no sink; browser fechado antes do download grande para libertar RAM. |
| **3** | **Feito:** app Celery `tubequant_meta_ai`, fila `meta_ai` (config `meta_ai_celery_queue`), tarefas `tubequant.meta_ai.generate_image` / `generate_video`; worker Docker `meta_ai_worker` no stack por defeito (`make dev`, `docker-compose.yml` e `docker-compose.tubequant.yml`), `--concurrency=1`, `--max-tasks-per-child=3`, `META_AI_WORKER_MEM_LIMIT`; **lock Redis** `tubequant:meta_ai:playwright_session` serializa imagem+vídeo em toda a frota (uma `storage_state` = um feed Meta partilhado). Logs no logger `meta_ai.celery` (linhas `meta_ai task=start|done|error`). Enfileirar: `app.integrations.meta_ai_playwright.enqueue.enqueue_meta_ai_generate_image` / `_video`. |
| **4** | **Feito:** `platform_settings` + `GET`/`PUT /api/admin/meta-ai-playwright`; merge na factory com `db=`; worker Celery com `SessionLocal` + `get_meta_ai_generation_port(db=…)`; UI no Admin vídeo; secção **5.1–5.2** (admin + rotação de sessão). |

---

## 9. Checklist de remoção futura (“parou de funcionar”)

1. Definir `META_AI_PLAYWRIGHT_ENABLED=0` (ou remover variáveis).  
2. Remover o pacote `app/integrations/meta_ai_playwright/` (ou nome escolhido).  
3. Remover entradas na factory / `get_meta_ai_generation_port`, chaves em `platform_settings_service` e endpoints `/api/admin/meta-ai-playwright`.  
4. Remover o serviço `meta_ai_worker` do Compose, tarefas em `celery_worker.py` / `enqueue.py`, e rotas API dedicadas, se existirem.  
5. Remover testes `test_meta_ai_*`.  
6. Manter `services/extensions/` como arquivo de referência ou apagar se não for necessário — **não** afecta o build.  
7. Actualizar este doc com data de descontinuação (opcional).

Nenhum passo acima deve exigir alterar contratos centrais de utilizador, pagamentos ou render MoviePy.

---

## 10. Referência rápida aos ficheiros-base (somente leitura)

- `services/extensions/1.0.0_0/manifest.json` — URLs e permissões.  
- `services/extensions/1.0.0_0/flowContentScript.js` — fluxo completo (minificado; usar pesquisa por `data-testid`, `select-trigger`, `generated-video`).  
- `services/extensions/1.0.0_0/background.js` — envio ao composer em popup Meta (padrão de polling de mensagens assistente).  
- `services/extensions/2.0.2.0_0/` — variante mais recente da mesma ideia; comparar se a UI divergir.

---

## 11. Manutenção

- Quando a Meta alterar o front, esperar **`erro_codigo=ui_changed`** nos logs; corrigir **só** o adapter.  
- Revisitar trimestralmente se o produto ainda quer manter o conector activo.

---

*Documento orientado a implementação; não substitui aconselhamento jurídico sobre ToS ou uso de dados.*
