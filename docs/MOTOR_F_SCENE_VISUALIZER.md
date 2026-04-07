# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** cronológico a partir do roteiro de áudio: **uma única chamada ao LLM** devolve um **array JSON** com cenas (~15–20s de conteúdo cada), tempo estimado, resumo do áudio e um prompt B-Roll em inglês. Não gera imagens (evita custo de API de imagem); entrega **prompts prontos** para Midjourney, Leonardo.ai ou DALL·E.

---

## Objetivo

Em vídeos Dark Tech/Global de alta retenção, o roteiro de áudio sozinho não basta — é preciso **direção de arte** alinhada ao áudio.

- **Sincronia:** `timestamp_estimated` e `audio_segment` vêm **do modelo** no JSON (formato pedido no system prompt), não há tokenização NLTK nem pipeline por frase no backend.
- **Estilo:** o prompt do sistema exige 8k, cinematic lighting, dramatic contrast, photorealistic, dark tech; caos/erros → vermelho/digital; sucesso → neon azul/verde.
- **Curadoria:** o TubeQuant entrega o prompt certo e na ordem certa; o usuário cola no gerador de imagens.

---

## Backend

### Endpoint

**POST** `/api/llm/generate-visual-script`

- **Body:** `VisualScriptRequest` → `{ "script": "roteiro completo de áudio (texto)" }` (mín. 50 caracteres). Campos extras no JSON são **ignorados** (`extra="ignore"`).
- **Resposta:** `VisualScriptResponse` → `{ "scenes": [ { "timestamp_estimated", "audio_segment", "scene_prompt_en", "scene_description_pt?" }, ... ] }`

### Schemas (Pydantic)

- **VisualScriptRequest:** apenas `script`.
- **VisualSceneItem:**  
  - `timestamp_estimated`: ex. `"0:00-0:15"`  
  - `audio_segment`: resumo curto (1 linha) do que a voz diz naquele trecho  
  - `scene_prompt_en`: prompt em inglês para imagem  
  - `scene_description_pt`: opcional, default `""` (compatibilidade com a UI)
- **VisualScriptResponse:** `scenes: List[VisualSceneItem]`

### Pipeline (LLM)

- Tudo em **`apps/api/app/api/llm.py`**: constante **`VISUAL_SCRIPT_SYSTEM`**, montagem do user prompt com o roteiro (até ~12k caracteres), **`llm_service.generate_content`** (`request_type="script_generation"`, `max_tokens=3000`, `temperature=0.4`).
- **`_parse_visual_scenes_from_llm`**: aceita JSON array puro ou objeto com chave `scenes`; tolera bloco markdown \`\`\`json.

### PDF / SyncEngine

- **`export_production_guide`** usa **`calculate_sync_guide(clean_script, visual_prompts)`** em `script_sync.py` para montar a tabela do PDF a partir do roteiro completo e da lista de `scene_prompt_en`.

### Arquivos

- `apps/api/app/api/llm.py`: `generate_visual_script`, `export_production_guide`
- `apps/api/app/services/script_sync.py`: `calculate_sync_guide`
- `apps/api/app/services/production_guide_pdf.py`: montagem do PDF

### Custo / tuning

O número de cenas e os timestamps vêm **da resposta do LLM**, não de env `VISUAL_SCENE_*`. Comentários em `apps/api/.env.example` com `VISUAL_SCENE_MAX_SCENES`, `VISUAL_SCENE_MAX_WORKERS`, etc. referem-se a um **pipeline antigo (removido)** e **não** controlam este endpoint. Ajustes finos: prompt em `VISUAL_SCRIPT_SYSTEM`, `max_tokens` / `temperature` na chamada `generate_content`, ou configuração dos provedores via **hybrid LLM** no produto.

---

## Frontend

### API (starter.ts)

- **generateVisualScript(script: string): Promise<VisualScriptResponse>**  
  Chama `POST /api/llm/generate-visual-script` com `{ script }`.

### Central do Kit Viral

- Seção **“Guia Visual de Cenas”** (Motor F):
  - Sem `visual_scenes`: botão **“Gerar guia visual de cenas”** → `generateVisualScript(kit.script)`, persiste em `kit.visual_scenes` (sessionStorage) e exibe a tabela.
  - Com `visual_scenes`: tabela com **Tempo (est.)**, **O que a voz diz**, **Prompt**, **Copiar prompt**.

- **KitViralPayload** inclui `visual_scenes?: VisualSceneItem[]`.
- i18n: chaves em `kitViral` (pt-BR, en, es).

---

## Fluxo do usuário

1. Gera o roteiro no Gerador de Conteúdo (Motor C).
2. Abre a **Central do Kit Viral**.
3. Em **“Guia Visual de Cenas”**, clica em **“Gerar guia visual de cenas”** (uma chamada à API).
4. A tabela mostra tempo, resumo do áudio e prompt em inglês por cena.
5. **“Copiar prompt”** por linha → Midjourney ou DALL·E.

---

## Resumo

| Item | Onde |
|------|------|
| Endpoint | `POST /api/llm/generate-visual-script` |
| Payload do Kit | `visual_scenes: VisualSceneItem[]` (sessionStorage) |
| UI | Central do Kit Viral → “Guia Visual de Cenas” |
| Estilo dos prompts | Definido em `VISUAL_SCRIPT_SYSTEM` (8k, cinematic, dark tech) |

Geração de imagem “grátis” (Pollinations, SD local) pode vir em fase futura; o foco atual é **entregar o prompt de elite** para o usuário usar no Midjourney/DALL·E.
