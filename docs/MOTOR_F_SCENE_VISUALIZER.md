# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** para **retenção e monetização** (canal dark): **uma chamada LLM** devolve um **array JSON** com **muitas cenas curtas** (~4–6s no corpo do vídeo; hook 0:00–0:30 mais rápido; últimos ~20% um pouco mais lentos), alinhado a **~10–15 estímulos visuais por minuto**. Não gera imagens; entrega **prompts** para Midjourney, Leonardo.ai ou DALL·E.

**Meta de quantidade:** a API estima a duração da fala (~**155 palavras/min**) e calcula `TARGET_SCENE_COUNT ≈ duração_seg / 5` (teto **200** cenas), passando isso no prompt. **`max_tokens`** de saída escala com a meta (~110 tokens/cena, máx. 32k).

No **Kit Viral**, a coluna **Narração** continua vinda do **roteiro fatiado em N blocos de palavras** (`calculateSyncGuide` no front), com **N = número de cenas** devolvidas — igual ao PDF (`calculate_sync_guide`).

---

## Objetivo

Em vídeos Dark Tech/Global de alta retenção, o roteiro sozinho não basta — é preciso **ritmo visual constante** (trocar estímulo antes do cérebro cansar).

- **Pacing:** pedido explícito no system prompt (hook 2–3s; meio 4–6s; clímax 5–7s).
- **LLM:** devolve `timestamp_estimated`, `audio_segment` curto (≤12 palavras) e `scene_prompt_en`.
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

- **`apps/api/app/api/llm.py`**: **`VISUAL_SCRIPT_SYSTEM`**, métricas (`_visual_script_targets`, `_visual_script_max_tokens`), roteiro até ~12k caracteres, **`generate_content`** (`request_type="script_generation"`, `max_tokens` dinâmico, `temperature≈0.35`).
- **`_parse_visual_scenes_from_llm`**: aceita JSON array puro ou objeto com chave `scenes`; tolera bloco markdown \`\`\`json.

### PDF / SyncEngine

- **`export_production_guide`** usa **`calculate_sync_guide(clean_script, visual_prompts)`** em `script_sync.py` para montar a tabela do PDF a partir do roteiro completo e da lista de `scene_prompt_en`.

### Arquivos

- `apps/api/app/api/llm.py`: `generate_visual_script`, `export_production_guide`
- `apps/api/app/services/script_sync.py`: `calculate_sync_guide`
- `apps/api/app/services/production_guide_pdf.py`: montagem do PDF

### Custo / tuning

A **quantidade alvo** de cenas é derivada do **número de palavras** (e heurística 155 wpm + ~5s/cena); timestamps e `audio_segment` vêm **do LLM** dentro desse briefing. Comentários `VISUAL_SCENE_*` no `.env.example` são **legado** e não governam este endpoint. Ajustes: `VISUAL_SCRIPT_SYSTEM`, fatores em `_visual_script_targets` / `_visual_script_max_tokens`, ou provedores no **hybrid LLM**.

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
