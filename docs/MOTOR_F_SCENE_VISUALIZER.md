# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** para **retenção e monetização** (canal dark): **uma ou mais chamadas LLM** devolvem um **array JSON** com **muitas cenas curtas** (~4–6s no corpo; hook 0:00–0:30 ~2–3s; últimos ~20% ~5–7s), alinhado a **~10–15 estímulos visuais por minuto**. Não gera imagens; entrega **prompts** para Midjourney, Leonardo.ai ou DALL·E.

**Meta de quantidade (tabela canal dark, ~155 wpm):** ~5 min → 50–75 cenas; ~8 min → 80–110; ~10 min → 100–140; ~15 min → 130–180; ~20 min → 150–220. Roteiros longos: o endpoint **parte o texto em chunks** (~95 cenas por chamada) para evitar JSON truncado. **`max_tokens`** escala com a meta (~85 tokens/cena por chunk).

No **Kit Viral**, a coluna **Narração** vem do **roteiro fatiado** em batidas ~**7 s** de voz (`calculateSyncGuide`), com mapeamento dos **B-roll** às cenas da API.

---

## Objetivo

Em vídeos Dark Tech/Global de alta retenção, o roteiro sozinho não basta — é preciso **ritmo visual constante** (trocar estímulo antes do cérebro cansar).

- **Pacing:** pedido explícito no system prompt (hook 2–3s; meio 4–6s; clímax 5–7s).
- **LLM:** devolve `timestamp_estimated`, `audio_segment` micro-frase (≤~8 palavras, só texto do roteiro) e `scene_prompt_en` compacto.
- **Estilo:** 8k, cinematic, dark tech; caos → vermelho/digital; sucesso → neon azul/verde.
- **Curadoria:** prompts na ordem do roteiro; o editor aplica zoom/corte/texto/gráfico além de imagem nova.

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

- **`apps/api/app/api/llm.py`**: **`VISUAL_SCRIPT_SYSTEM`**, `_visual_script_targets` (faixas por duração), chunking (`_VISUAL_SCRIPT_CHUNK_TARGET_MAX`), roteiro até ~12k caracteres, **`generate_content`** (`request_type="script_generation"`, `max_tokens` dinâmico, `temperature≈0.35`).
- **`_parse_visual_scenes_from_llm`**: aceita JSON array puro ou objeto com chave `scenes`; tolera bloco markdown \`\`\`json.

### PDF / SyncEngine

- **`export_production_guide`** usa **`calculate_sync_guide(clean_script, visual_prompts)`** em `script_sync.py` para montar a tabela do PDF a partir do roteiro completo e da lista de `scene_prompt_en`.

### Arquivos

- `apps/api/app/api/llm.py`: `generate_visual_script`, `export_production_guide`
- `apps/api/app/services/script_sync.py`: `calculate_sync_guide`
- `apps/api/app/services/production_guide_pdf.py`: montagem do PDF

### Custo / tuning

A **quantidade alvo** segue a **tabela por duração estimada** (155 wpm + segundos por batida conforme faixa de minutos); timestamps e `audio_segment` vêm **do LLM**. Ajustes: `VISUAL_SCRIPT_SYSTEM`, `_visual_script_targets`, `_VISUAL_SCRIPT_CHUNK_TARGET_MAX`, `_visual_script_max_tokens`, ou provedores no **hybrid LLM**.

---

## Frontend

### API (starter.ts)

- **generateVisualScript(script: string): Promise<VisualScriptResponse>**  
  Chama `POST /api/llm/generate-visual-script` com `{ script }`.

### Central do Kit Viral

- Seção **“Guia Visual de Cenas”** (Motor F):
  - Sem `visual_scenes`: botão **“Gerar guia visual de cenas”** → `generateVisualScript(kit.script)`, persiste em `kit.visual_scenes` (sessionStorage) e exibe a tabela.
  - Com `visual_scenes`: tabela com **Tempo (est.)**, **O que a voz diz**, **Prompt**, **Prompt**.

- **KitViralPayload** inclui `visual_scenes?: VisualSceneItem[]`.
- i18n: chaves em `kitViral` (pt-BR, en, es).

---

## Fluxo do usuário

1. Gera o roteiro no Gerador de Conteúdo (Motor C).
2. Abre a **Central do Kit Viral**.
3. Em **“Guia Visual de Cenas”**, clica em **“Gerar guia visual de cenas”** (uma chamada à API).
4. A tabela mostra tempo, resumo do áudio e prompt em inglês por cena.
5. **“Prompt”** por linha → Midjourney ou DALL·E.

---

## Resumo

| Item               | Onde                                                          |
| ------------------ | ------------------------------------------------------------- |
| Endpoint           | `POST /api/llm/generate-visual-script`                        |
| Payload do Kit     | `visual_scenes: VisualSceneItem[]` (sessionStorage)           |
| UI                 | Central do Kit Viral → “Guia Visual de Cenas”                 |
| Estilo dos prompts | Definido em `VISUAL_SCRIPT_SYSTEM` (8k, cinematic, dark tech) |

Geração de imagem “grátis” (Pollinations, SD local) pode vir em fase futura; o foco atual é **entregar o prompt de elite** para o usuário usar no Midjourney/DALL·E.
