# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** cronológico a partir do roteiro de áudio: **uma cena por frase** (semantic scene splitting), com tempo estimado por frase e um prompt B-Roll exclusivo. Isso evita blocos fixos de 15–20s ou parágrafos inteiros com uma única imagem.

---

## Objetivo

Em vídeos Dark Tech/Global de alta retenção, o roteiro de áudio sozinho não basta — é preciso **direção de arte** alinhada ao áudio. O Motor F não gera imagens (evitando custo de API); ele gera **prompts cronológicos** que o usuário cola no Midjourney, Leonardo.ai ou DALL·E.

- **Sincronia:** quebra em **sentenças** (NLTK `punkt` + fallback regex); duração ≈ caracteres (heurística) combinada com **155 wpm** para suavizar.
- **Anti-repetição:** categorias visuais (CHAR / ENV / MACRO / ABSTRACT) nas frases anteriores → instrução extra à IA para variar ângulo (paralelizado com até 5 workers).
- **Lógica visceral:** caos/dívida → acentos vermelhos digitais; ordem/prosperidade → verde neon; clareza → azul — ver `scene_engine.py`.
- **Estilo:** 8k, cinematic lighting, dramatic contrast, photorealistic, dark tech aesthetic.

---

## Backend

### Endpoint

**POST** `/api/llm/generate-visual-script`

- **Body:** `VisualScriptRequest` → `{ "script": "roteiro completo de áudio (texto)" }`
- **Resposta:** `VisualScriptResponse` → `{ "scenes": [ { "timestamp_estimated", "audio_segment", "scene_prompt_en" }, ... ] }`

### Schemas (Pydantic)

- **VisualScriptRequest:** `script: str` (mín. 50 caracteres).
- **VisualSceneItem:**  
  - `timestamp_estimated`: ex. `"0:00 - 0:15"` (calculado pela timeline por frase)  
  - `audio_segment`: **texto da frase** (narração daquela cena)  
  - `scene_prompt_en`: prompt em inglês para imagem (Midjourney/DALL·E)
- **VisualScriptResponse:** `scenes: List[VisualSceneItem]`

### Pipeline (LLM)

- `scene_engine.py`: tokenização, estimativa de duração, prompts sistema/usuário, anti-redundância, geração paralela de prompts.
- `production_guide_service.py`: `run_sentence_level_visual_pipeline` orquestra frases → timeline → N chamadas ao LLM.
- Cada chamada pede **apenas o prompt de imagem** em inglês (sem JSON em massa).

### PDF / SyncEngine

- `script_sync.calculate_sync_guide_from_aligned_scenes`: monta a tabela do PDF usando **audio_segment + timestamp** de cada cena (não redivide o roteiro inteiro em N fatias de palavras).

### Arquivos

- `apps/api/app/api/llm.py`: `generate_visual_script`, `export_production_guide`
- `apps/api/app/services/scene_engine.py`, `production_guide_service.py`, `script_sync.py`

### Custo / tuning (env e body)

Variáveis de ambiente (ver `apps/api/.env.example`):

| Variável | Default | Descrição |
|----------|---------|-----------|
| `VISUAL_SCENE_MAX_SCENES` | `150` | Teto de frases/cenas por roteiro |
| `VISUAL_SCENE_MAX_WORKERS` | `5` | Chamadas LLM em paralelo (1–16) |
| `VISUAL_SCENE_WPM` | `155` | Palavras/min para estimativa de tempo (80–300) |
| `VISUAL_SCENE_PARALLEL` | `true` | `false` força geração **sequencial** de prompts (mais lento, menos pico de concorrência) |

**POST** `/api/llm/generate-visual-script` aceita os mesmos campos opcionais no JSON: `max_scenes`, `max_workers`, `parallel`, `wpm` (sobrescrevem o env por request).

---

## Frontend

### API (starter.ts)

- **generateVisualScript(script: string): Promise<VisualScriptResponse>**  
  Chama `POST /api/llm/generate-visual-script` com `{ script }`.

### Central do Kit Viral

- Nova seção **“Guia Visual de Cenas”** (Motor F):
  - Se **não** houver `visual_scenes` no kit: botão **“Gerar guia visual de cenas”** que chama `generateVisualScript(kit.script)`, persiste o resultado em `kit.visual_scenes` (sessionStorage) e exibe a tabela.
  - Se houver `visual_scenes`: **tabela tipo timeline** com colunas:
    - **Tempo (est.)** — `timestamp_estimated`
    - **O que a voz diz** — `audio_segment`
    - **O que mostrar na tela (Prompt)** — `scene_prompt_en`
    - **Ação** — botão **“Copiar prompt”** por linha (copia `scene_prompt_en`).

- **KitViralPayload** passa a incluir `visual_scenes?: VisualSceneItem[]`.
- i18n: chaves em `kitViral` para título da seção, descrição, cabeçalhos da tabela, botões e mensagens de sucesso/erro (pt-BR, en, es).

---

## Fluxo do usuário

1. Gera o roteiro no Gerador de Conteúdo (Motor C).
2. Abre a **Central do Kit Viral**.
3. Na seção **“Guia Visual de Cenas”**, clica em **“Gerar guia visual de cenas”** (uma chamada à API).
4. A tabela aparece com tempo, resumo do áudio e prompt em inglês por cena.
5. Para cada cena, clica em **“Copiar prompt”** e cola no Midjourney ou DALL·E.

O valor está na **curadoria**: o TubeQuant entrega o prompt certo e na ordem certa; o usuário só executa no editor de imagens.

---

## Resumo

| Item | Onde |
|------|------|
| Endpoint | `POST /api/llm/generate-visual-script` |
| Payload do Kit | `visual_scenes: VisualSceneItem[]` (persistido no sessionStorage) |
| UI | Central do Kit Viral → seção “Guia Visual de Cenas” → tabela + “Copiar prompt” |
| Estilo dos prompts | 8k, cinematic lighting, dark tech, photorealistic (definido no prompt da LLM) |

Geração de imagem “grátis” (ex.: Pollinations, Stable Diffusion local) pode ser tratada em fase futura; o foco atual é **entregar o prompt de elite** para o usuário usar no Midjourney/DALL·E.
