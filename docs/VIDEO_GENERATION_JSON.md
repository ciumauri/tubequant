# TubeQuant — Geração de Vídeo a partir de JSON

> **Outro pipeline:** vídeo final a partir de **clipes de stock** (Pexels/Pixabay) + narração — módulo `services/stock_video`, worker `workers/stock_video_worker.py`. Documentação: [`STOCK_VIDEO_PIPELINE.md`](./STOCK_VIDEO_PIPELINE.md).

**Estratégia admin `local_stock_hybrid`:** com narração, o worker alterna **por cena** (1-based): ímpares → clipes stock a partir de `stock_query` / `b_roll_prompt`; pares → imagem em `src` (Ken Burns), como em `local`. Requer as mesmas chaves stock que `local_stock`. Ver [`ESTRATEGIA_CANAIS_DARK_OPERACIONAL.md`](./ESTRATEGIA_CANAIS_DARK_OPERACIONAL.md).

Especificação para implementar no TubeQuant a **criação de vídeos a partir de um payload JSON**. O sistema é **independente**: toda a lógica (validação, geração com moviepy/ffmpeg) fica dentro do TubeQuant, sem depender de serviços externos como o video_editing_api. O fluxo é assíncrono: o cliente envia o JSON, recebe um `task_id`, e faz polling até o vídeo estar pronto.

---

## 0. Boss Final: de Automação de Assets a Engine de Renderização

Este módulo é o **“Boss Final”** da arquitetura do TubeQuant: transforma o sistema de uma ferramenta de automação de assets em uma **Engine de Renderização completa**.

| Princípio | Benefício |
|-----------|-----------|
| **Independente (sem APIs externas de edição)** | Controle total de **custo** e **qualidade** na sua mão. |
| **Clean Architecture + Use Cases** | Se amanhã trocar o moviepy por **ffmpeg puro** (ou outro motor), o resto do sistema nem sente: o contrato (DTOs, fila, status) permanece; só a camada de infraestrutura (motor de renderização) troca. |
| **Worker desacoplado** | Escalabilidade: subir mais workers em máquinas baratas (AWS, VPS) apontando para a mesma fila (Redis/SQS). |
| **Zero custo de API extra** | Só se paga servidor (EC2/VPS) e storage (R2). |
| **Efeito cinema** | Zoom progressivo (ex.: 1.5x–2.0x) dá vida à imagem estática, estilo documentário de alta qualidade. |

O roteiro de implementação em blocos lógicos está no **§9**.

---

## 1. Visão Geral

| Aspecto | Descrição |
|---------|-----------|
| **Objetivo** | Gerar vídeos (slides de imagens com zoom, resolução configurável) a partir de uma estrutura JSON enviada pela aplicação |
| **Arquitetura** | **Worker independente**: API apenas valida e enfileira; um processo/serviço de worker consome a fila e gera o vídeo. Hoje pode rodar no **mesmo servidor** que a API; depois pode ser movido para **outro servidor**, **Cloudflare** (onde fizer sentido) ou **AWS free tier** sem mudar contrato. |
| **Modelo** | Request → validação → **fila** → worker processa → resultado em DB/storage; cliente faz polling por `task_id` na API. |
| **Stack** | FastAPI (API), worker (Python + moviepy, Pillow, ffmpeg), fila (Redis, SQS ou DB), opcional object storage (S3, R2) |

---

## 2. Contrato JSON (entrada)

O payload é um **array de grupos**. Cada grupo define resolução e cenas; cada cena contém elementos (hoje apenas tipo `image`).

### 2.1 Estrutura global

```json
[
  {
    "resolution": "full-hd",
    "scenes": [
      {
        "elements": [
          {
            "type": "image",
            "src": "https://exemplo.com/imagem.png",
            "position": "center-center",
            "duration": 5,
            "zoom": 1.5
          }
        ]
      }
    ]
  }
]
```

### 2.2 Campos por nível

| Nível | Campo | Obrigatório | Descrição |
|-------|--------|-------------|-----------|
| **Grupo** | `resolution` | Sim | `"full-hd"` \| `"hd"` \| `"sd"` → (1920×1080), (1280×720), (640×480) |
| **Grupo** | `scenes` | Sim | Array de cenas |
| **Cena** | `elements` | Sim | Array de elementos (imagem, etc.) |
| **Elemento** | `type` | Sim | `"image"` (outros tipos podem ser estendidos depois) |
| **Elemento** | `src` | Sim | URL da imagem (GET público para download) |
| **Elemento** | `position` | Sim | Posição no frame (ver tabela abaixo) |
| **Elemento** | `duration` | Não | Segundos por imagem (default: 10) |
| **Elemento** | `zoom` | Não | Fator de zoom progressivo (default: 2.0) |
| **Elemento** | `stock_query` | Não | Termos para stock (`local_stock`). Aliases aceites: `b_roll_prompt`, `prompt_b_roll`, `visual_prompt`, `what_to_show`, `scene_prompt_en`, `b_roll`, etc. |
| **Cena** | `b_roll_prompt` | Não | Prompt B-roll para **toda** a cena: copiado para elementos que não tenham `stock_query`. Mesmos aliases que em `stock_query` (nível cena). |

### 2.3 Valores de `position`

| Valor | Descrição |
|-------|-----------|
| `center-center` | Centro (equivalente a `"center"`) |
| `top-left` | Canto superior esquerdo |
| `top-right` | Canto superior direito |
| `bottom-left` | Canto inferior esquerdo |
| `bottom-right` | Canto inferior direito |
| `center-top` | Centro-topo |
| `center-bottom` | Centro-base |

### 2.4 Limites (validação)

| Limite | Valor | Observação |
|--------|--------|------------|
| Duração total (todas as cenas/elementos) | 1200 s | Somatório de `duration` de todos os elementos |
| Cenas por grupo | 10 | `len(scenes)` por grupo |

Validação deve falhar com mensagem clara (ex.: "Duração total excede 1200 segundos", "Grupo X está faltando 'resolution' ou 'scenes'").

---

## 3. Fluxo assíncrono

| Etapa | Ação |
|-------|------|
| 1 | Cliente envia **POST** com body JSON (array de grupos). |
| 2 | Servidor valida o JSON (estrutura + limites). |
| 3 | Se inválido → **400** com mensagem. |
| 4 | Se válido → **publica job na fila** (API não executa o vídeo), retorna **202** com `{ task_id, status_url }`. |
| 5 | **Worker** (processo separado, mesmo host ou outro) consome o job: baixa imagens, monta clipes (moviepy), aplica zoom, concatena, gera MP4 (libx264), persiste resultado (DB + opcional storage). |
| 6 | Cliente faz polling em **GET** `/api/video/generation-status/{task_id}`. |
| 7 | Quando `state == "SUCCESS"` → `result` contém `output_files` (lista de caminhos ou URLs). Quando `FAILURE` → `result` com `error`. |

---

## 4. Endpoints (API a implementar no TubeQuant)

Seguindo o padrão de **IMAGE_ASYNC_FLOW** (thumbnail/imagem assíncrona), sugere-se:

| Método | Rota | Descrição |
|--------|------|-----------|
| **POST** | `/api/video/generate-from-json` | Recebe o JSON de grupos/cenas/elementos. Valida, enfileira tarefa, retorna `{ task_id, status_url }`. |
| **GET** | `/api/video/generation-status/{task_id}` | Retorna `status` (`pending` \| `processing` \| `completed` \| `failed`), e ao concluir: `output_files` (URLs ou paths), `error_message` se falha. |

---

## 5. Backend — implementação no TubeQuant

A geração de vídeo é feita **inteiramente dentro do TubeQuant**: validação do JSON, download de imagens, montagem com moviepy e export em MP4 (ffmpeg). Nenhum serviço externo (video_editing_api ou outro) é utilizado.

### 5.1 Estrutura de módulo (apps/api)

```
apps/api/
├── video/
│   ├── __init__.py
│   ├── domain/
│   │   └── video_spec.py          # DTOs / contrato JSON (Group, Scene, Element)
│   ├── application/
│   │   └── use_cases/
│   │       └── generate_video_from_json_use_case.py
│   └── infrastructure/
│       └── moviepy_video_builder.py  # json_to_video (download, ImageClip, zoom, concat, write)
├── api/
│   └── video.py                   # Router: generate-from-json, generation-status
└── models/
    └── video_generation_task.py   # VideoGenerationTask (task_id, status, output_files, error)
```

- **Persistência:** tabela `video_generation_tasks` (id, user_id, status, progress, current_step, output_files JSON, error_message, created_at, updated_at), análogo a `image_generation_tasks`. O worker atualiza essa tabela (e grava MP4 no R2, URLs em `output_files`). Valores sugeridos de `current_step`: `Enfileirado` → `Baixando Assets` → `Renderizando` → `Finalizado`.
- **Worker:** processo ou serviço **separado** que só consome a fila e escreve no DB/storage (ver §5.3). Não usar BackgroundTasks para a geração pesada; assim o worker pode rodar no mesmo servidor hoje e em outro servidor ou na nuvem depois.

### 5.2 Dependências de runtime

| Dependência | Onde | Uso |
|-------------|------|-----|
| **ffmpeg** | Worker | Encode do vídeo (libx264); não é necessário na API |
| **ImageMagick** | Worker | Suporte a TextClip no moviepy (opcional; só se no futuro houver texto/legenda) |
| **Python** | Worker | moviepy, Pillow, requests; o worker pode ter seu próprio `requirements.txt` ou compartilhar com a API |

- **API:** não precisa de ffmpeg/moviepy; só valida JSON, publica na fila e lê status da tabela.
- **Worker:** precisa de Python, ffmpeg, moviepy, Pillow, requests; opcional ImageMagick. Variáveis: URL do broker (Redis/SQS), conexão com o mesmo DB do TubeQuant (para atualizar `video_generation_tasks`), opcional credenciais de object storage.

### 5.3 Worker independente e cenários de deploy

O worker deve ser pensado como **serviço independente**: comunica com o resto do sistema apenas por **fila** (job payload) e **persistência** (DB + opcional object storage). Assim, pode rodar no mesmo host que a API hoje e, no futuro, em outro servidor, em Cloudflare (onde couber) ou na AWS free tier, sem alterar a API.

| Cenário | Onde roda o quê | Fila / broker | Observações |
|--------|------------------|----------------|-------------|
| **Mesmo servidor** | API + worker no mesmo host | Redis (local ou container) ou fila em DB | Mais simples: um processo FastAPI, outro processo worker (Celery ou script que consome Redis/DB). Redis free tier local ou mesmo instância. |
| **Outro servidor (futuro)** | API em um host, worker em outro | Redis ou SQS acessível pelos dois | Worker só precisa: ler da fila, conectar no mesmo DB (ou replicar status via API se preferir), escrever vídeos em storage acessível (S3/R2) e atualizar tarefa. |
| **Cloudflare** | Edge/API no Cloudflare; **processamento pesado não roda no Workers** | Cloudflare Queues (ou Redis/SQS externo) | Workers do Cloudflare não executam ffmpeg/moviepy. Usar Cloudflare para: API (se adaptar), fila (Queues), storage (R2). O **worker que gera o vídeo** continua em um ambiente com Python+ffmpeg (mesmo servidor ou AWS). |
| **AWS free tier** | API e/ou worker na AWS | ElastiCache Redis (free tier limitado) ou **SQS** (free tier generoso) ou fila em RDS | Worker em **EC2 t2.micro** (free tier 12 meses) ou **Lambda** (15 min timeout, até 10 GB memória; pode servir para vídeos curtos; para vídeos longos preferir EC2 ou ECS). Fila em SQS: API publica, worker (EC2/Lambda) consome. |

Recomendações de desenho:

- **Contrato da fila:** payload com `task_id`, `user_id`, `config` (JSON de grupos/cenas). Worker recebe só isso; busca o que mais precisar (ex.: URLs de imagens já vêm no `config`).
- **Sem estado no worker:** não depender de arquivos ou estado local da API; resultado sempre em DB + URLs em object storage (S3/R2) para download.
- **Configuração por ambiente:** broker URL e opção de fila (Redis, SQS, ou DB poll) via variáveis de ambiente, para trocar de “mesmo servidor” para “worker na AWS” só mudando config.
- **Health/readiness:** worker pode expor um endpoint mínimo (ou só log) para “estou vivo e consumindo a fila”; em deploy separado, um load balancer ou scheduler pode checar isso.

### 5.4 Variáveis de ambiente (resumo)

| Variável | Onde | Descrição |
|----------|------|-----------|
| `VIDEO_QUEUE_BROKER_URL` | API + Worker | Redis: `redis://localhost:6379/0` ou SQS (via boto3). API publica; worker consome. |
| `VIDEO_WORKER_RESULT_BACKEND` | Worker | Opcional; se Redis, para resultado Celery-style; se não, resultado só em DB. |
| `DATABASE_URL` | API + Worker | Worker usa para atualizar `video_generation_tasks`. |
| `VIDEO_OUTPUT_STORAGE_*` | Worker | Opcional: tipo (s3, r2), bucket, credenciais; para gravar MP4 e retornar URLs em `output_files`. |

---

## 6. Lógica de geração (a implementar no TubeQuant)

Algoritmo a ser implementado no `moviepy_video_builder` (ou equivalente):

1. Para cada **grupo**: definir resolução via `RESOLUTION_MAP[resolution]`.
2. Para cada **cena** do grupo: para cada **elemento** com `type == "image"`:
   - Download da imagem por `requests.get(src)`.
   - Abrir com PIL, salvar em arquivo temporário.
   - Criar `ImageClip` com duração e resolução do grupo.
   - Aplicar posição e efeito de zoom progressivo (`apply_zoom_effect`).
   - Acumular clipes da cena.
3. Concatenar clipes da cena com `concatenate_videoclips(..., method="compose")`.
4. Concatenar todas as cenas do grupo em um único vídeo.
5. Salvar com `write_videofile(path, fps=25, codec="libx264")` e adicionar path a `output_files`.
6. Retornar lista de arquivos gerados; fazer **upload para Cloudflare R2** (ou S3) e persistir URLs em `output_files` na tabela e no resultado.

**Zoom “premium”:** função `make_zoom` (ou equivalente) que aplica `clip.resize` proporcionalmente ao tempo — zoom progressivo suave (ex.: 1.5x a 2.0x) para efeito documentário. A implementação concreta fica na infraestrutura (moviepy hoje; ffmpeg puro depois, se trocar).

*(O contrato JSON e essa lógica foram inspirados em um sistema externo; no TubeQuant tudo é implementado de forma independente.)*

---

## 7. Frontend (sugestão)

- **Chamada:** `POST /api/video/generate-from-json` com body = array de grupos (conforme §2).
- **Resposta:** `{ task_id, status_url }`.
- **Polling:** `GET /api/video/generation-status/{task_id}` a cada 1–2 s até `status === 'completed'` ou `'failed'`.
- **UI:** Botão **"Gerar Vídeo Final"** envia o JSON. Skeleton ou Progress Bar com status: **Enfileirado** → **Baixando Assets** → **Renderizando** → **Finalizado**. Mesmo padrão de polling das thumbs (IMAGE_ASYNC_FLOW). Ao concluir, exibir links de download ou preview a partir de `output_files` (URLs no R2).

---

## 8. Resumo

| Item | Onde (implementação no TubeQuant) |
|------|-----------------------------------|
| Contrato JSON | §2 deste doc; validação no use case ou em `video_spec` |
| Limites | Duração total 1200 s, 260 cenas por grupo (roteiros dark longform) |
| Endpoints | POST generate-from-json, GET generation-status (API só valida, enfileira e lê status) |
| Fila | Redis, SQS ou DB; API publica job; worker consome (independente do host) |
| Geração | Worker: moviepy, ffmpeg; resultado em DB + opcional S3/R2 |
| Fluxo | 202 + task_id → polling → output_files (URLs) ou error_message |
| Estrutura | video/ (domain, application, infrastructure), api/video.py, model video_generation_task |
| current_step (UI/worker) | Enfileirado → Baixando Assets → Renderizando → Finalizado |
| Deploy worker | §5.3: mesmo servidor, outro servidor, Cloudflare (fila/storage; worker com Python+ffmpeg fora), AWS free tier (SQS + EC2 ou Lambda) |
| Roteiro em blocos | §9: Passo 1 (contrato + modelo) → 2 (motor moviepy) → 3 (use case + worker + R2) → 4 (frontend) |

Ref.: **docs/IMAGE_ASYNC_FLOW.md** (padrão de tarefa assíncrona e polling), **docs/AUDIO_MODULE.md** (estrutura de módulo e BYOK).

---

## 9. Roteiro de implementação em blocos (para o Cursor)

Implementar na ordem abaixo. Cada bloco é autocontido; usar os prompts como guia.

---

### 🛡️ Passo 1: O Contrato e o Modelo (Domain)

Garante que nenhum payload inválido entre na fila: validação no domínio + persistência do status.

**O que criar:**

- **Modelo SQLAlchemy** `VideoGenerationTask` (seguir padrão de `ImageGenerationTask`): tabela `video_generation_tasks` com `id`, `user_id`, `status`, `progress`, `current_step`, `output_files` (JSON), `error_message`, `created_at`, `updated_at`.
- **Migration** Alembic para `video_generation_tasks` (ex.: `041_video_generation_tasks.py`).
- **Schemas Pydantic** em `video_spec.py` (domain): Group, Scene, Element (image), com validações de limite: **duração total 1200 s** e **máximo 260 cenas por grupo**. Resolução como Literal `full-hd` | `hd` | `sd`; position como Literal dos valores permitidos.

**Prompt para o Cursor:**

> Cursor, crie o modelo VideoGenerationTask no SQLAlchemy (seguindo o padrão das tarefas de imagem em `app/models/image_generation_task.py` e na migration `039_image_generation_tasks`) e os schemas Pydantic em `video_spec.py` (em `apps/api/app/video/domain/`) baseados na especificação de grupos, cenas e elementos do docs/VIDEO_GENERATION_JSON.md. Implemente as validações de limite: duração total de 1200s e no máximo 260 cenas por grupo. Inclua a migration Alembic (041) para a tabela `video_generation_tasks`.

---

### ⚙️ Passo 2: O Motor de Renderização (Infrastructure)

Aqui ocorre a mágica do moviepy. A interface (ex.: `IVideoBuilder` ou função pura chamada pelo use case) deve ser definida no domínio ou na aplicação; a implementação concreta com moviepy fica na infraestrutura, para no futuro poder trocar por ffmpeg puro sem afetar o resto.

**Lógica a implementar:**

- **Download assíncrono:** usar `httpx` ou `requests` para baixar as imagens (URLs do `config`) para um diretório temporário (ex.: `/tmp` ou `tempfile`).
- **Zoom progressivo:** função `make_zoom(clip, zoom_factor, duration)` que aplica `clip.resize` proporcionalmente ao tempo (ex.: zoom linear suave de 1.0 a `zoom_factor` ao longo de `duration`).
- **Resolução:** mapeamento fixo `full-hd` → (1920, 1080), `hd` → (1280, 720), `sd` → (640, 480).
- **Posição:** mapear strings (center-center, top-left, etc.) para o formato que o moviepy espera.
- **Pipeline:** por grupo → por cena → por elemento (image): download → ImageClip → posição → zoom → concatenar cenas → `write_videofile` (fps=25, codec=libx264). Retornar lista de paths (ou já fazer upload para R2 e retornar URLs).

**Prompt para o Cursor:**

> Cursor, implemente o motor de renderização em `apps/api/app/video/infrastructure/moviepy_video_builder.py`. Deve: (1) baixar imagens por URL com httpx ou requests para /tmp; (2) ter uma função make_zoom que aplique clip.resize proporcionalmente ao tempo para zoom progressivo; (3) usar mapeamento de resolução full-hd/hd/sd e de position conforme docs/VIDEO_GENERATION_JSON.md; (4) receber o config (lista de grupos/cenas/elementos), gerar MP4 por grupo e retornar lista de paths. A assinatura deve permitir que o use case chame sem conhecer moviepy (abstração para futura troca por ffmpeg puro).

---

### 🚀 Passo 3: O Worker Independente (Use Case + Fila)

A API não executa o vídeo; só valida, persiste a tarefa, enfileira o job e responde 202. O worker é um processo separado que consome a fila (Redis no MVP; SQS no futuro), executa o motor de renderização, faz upload do MP4 para o Cloudflare R2 e atualiza a tabela `VideoGenerationTask`.

**O que implementar:**

- **Use case** `generate_video_from_json_use_case.py`: recebe user_id e config (JSON já validado pelos schemas Pydantic); cria registro em `VideoGenerationTask` (status pending); publica job na fila (Celery ou worker customizado com Redis) com payload `task_id`, `user_id`, `config`; retorna `task_id` e `status_url`.
- **Tarefa do worker** (Celery ou equivalente): ao consumir o job, atualiza status para `processing` e `current_step` (ex.: "Baixando Assets", "Renderizando"); chama o motor (moviepy_video_builder); faz upload dos MP4 para R2; atualiza a tarefa com `output_files` (URLs), `status=completed` e `progress=100`, ou `status=failed` e `error_message`.
- **ffmpeg** deve estar instalado no sistema onde o worker roda (não na API).

**Prompt para o Cursor:**

> Cursor, implemente o generate_video_from_json_use_case.py em apps/api/app/video/application/use_cases/. Ele deve: (1) receber o JSON validado (schemas do video_spec), criar registro VideoGenerationTask (pending) e disparar uma tarefa para um worker (Celery ou worker customizado com Redis); (2) o worker deve baixar as imagens, usar o MoviePy (via moviepy_video_builder) para aplicar zoom e posição conforme o JSON, gerar o MP4 e salvar no Cloudflare R2, atualizando o status na tabela VideoGenerationTask ao final (current_step: Enfileirado -> Baixando Assets -> Renderizando -> Finalizado). A API só valida, enfileira e expõe GET de status; o worker roda como processo separado com ffmpeg instalado no SO.

---

### 📊 Passo 4: O Dashboard de Lançamento (Frontend)

Reutilizar o padrão de polling já usado para thumbnails (Kit Viral): botão dispara a geração, polling no endpoint de status, barra de progresso e mensagem por etapa.

**O que implementar:**

- Botão **"Gerar Vídeo Final"** que envia o JSON (grupos/cenas/elementos) para `POST /api/video/generate-from-json`.
- Após 202, iniciar polling em `GET /api/video/generation-status/{task_id}` (ex.: a cada 1,5 s).
- Exibir Skeleton ou Progress Bar com `current_step`: **Enfileirado** → **Baixando Assets** → **Renderizando** → **Finalizado**.
- Ao `status === 'completed'`, exibir links de download ou preview a partir de `output_files` (URLs R2). Ao `failed`, exibir `error_message`.

**Prompt para o Cursor:**

> Cursor, no frontend Next.js (apps/web), adicione o fluxo de "Gerar Vídeo Final" no dashboard de lançamento: botão que chama POST /api/video/generate-from-json com o JSON de grupos/cenas/elementos; usar o mesmo padrão de polling das thumbs (getImageTaskStatus): polling em GET /api/video/generation-status/{task_id}; exibir Progress Bar ou Skeleton com os passos Enfileirado -> Baixando Assets -> Renderizando -> Finalizado (current_step); ao concluir, mostrar links de download ou preview a partir de output_files.

---

### 💡 Por que essa arquitetura “mata a pau”

| Benefício | Como |
|-----------|------|
| **Zero custo de API extra** | Só se paga servidor (EC2/VPS) e storage (R2). |
| **Efeito cinema** | Zoom progressivo 1.5x–2.0x dá vida à imagem estática, estilo documentário. |
| **Escalabilidade** | Subir mais workers em máquinas baratas (AWS/VPS) apontando para a mesma fila Redis/SQS. |
| **Troca de motor** | Clean Architecture: trocar moviepy por ffmpeg puro só mexe na infraestrutura; use case e API intactos. |
| **Deploy flexível** | MVP: Redis no mesmo servidor; depois: worker em outro host, Cloudflare R2, SQS na AWS free tier. |
