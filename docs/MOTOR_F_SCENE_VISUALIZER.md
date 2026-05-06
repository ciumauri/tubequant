# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** para **retenção e monetização** (canal dark): **uma ou mais chamadas LLM** devolvem um **array JSON** com **muitas cenas curtas** (~4–6s no corpo; hook 0:00–0:30 ~2–3s; últimos ~20% ~5–7s), alinhado a **~10–15 estímulos visuais por minuto**. Não gera imagens; entrega **prompts** para Midjourney, Leonardo.ai ou DALL·E.

**Meta de quantidade (tabela canal dark, ~155 wpm):** ~5 min → 50–75 cenas; ~8 min → 80–110; etc.

**Vários pedidos `generate_content` em sequência (roteiro completo, sem parcial):** a meta de cenas segue 155 wpm e batidas do Kit Viral, com teto configurável. Roteiros longos são **particionados** (até ~**18 cenas** por pedido) para o JSON caber no output. Cada segmento reenvia só o **trecho de texto** correspondente e o **TARGET** daquele segmento; a linha de tempo pós-1.º bloco indica `timestamp` contíguo (não reiniciar em 0:00). O **HybridLLMService** reordena os BYOK (**Gemini → OpenAI → …**) e, se o JSON vier **truncado** (menos cenas do que o exigido para o segmento), **rejeita** e tenta o **próximo** cartão. **Não** existe fallback para “melhor parcial”: se **nenhum** passar no filtro, o utilizador recebe **erro 503** com detalhe amigável; se, após merge, o resultado ainda for degenerado (pouquíssimas cenas vs. meta ou o mesmo prompt repetido), o endpoint também devolve **503** (nada de guia a meio).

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

- **Body:** `VisualScriptRequest` → `{ "script": "roteiro completo de áudio (texto)" }` (corte de entrada alto — centenas de milhares de caracteres — roteiros de 20+ min). Campos extras no JSON são **ignorados** (`extra="ignore"`).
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

- **`apps/api/app/api/llm.py`**: **`VISUAL_SCRIPT_SYSTEM`**, `_visual_script_targets`, partição em segmentos (`_VISUAL_SCRIPT_SCENES_PER_LLM_CALL` / teto de cenas), roteiro até `_VISUAL_SCRIPT_MAX_INPUT_CHARS`, várias chamadas **`generate_content`** com `request_type="visual_script_generation"`, `max_tokens` por segmento, `temperature≈0.35`.
- **`_parse_visual_scenes_from_llm`**: aceita JSON array puro ou objeto com chave `scenes`; tolera bloco markdown \`\`\`json.

### PDF / SyncEngine

- **`export_production_guide`** usa **`calculate_sync_guide(clean_script, visual_prompts)`** em `script_sync.py` para montar a tabela do PDF a partir do roteiro completo e da lista de `scene_prompt_en`.

### Arquivos

- `apps/api/app/api/llm.py`: `generate_visual_script`, `export_production_guide`
- `apps/api/app/services/script_sync.py`: `calculate_sync_guide`
- `apps/api/app/services/production_guide_pdf.py`: montagem do PDF

### Custo / tuning

A **quantidade alvo** segue **155 wpm** e batidas do guia; timestamps e `audio_segment` vêm **do LLM** por segmento. Ajustes: `VISUAL_SCRIPT_SYSTEM`, `_visual_script_targets`, `_VISUAL_SCRIPT_MAX_TARGET_SCENES`, `_VISUAL_SCRIPT_SCENES_PER_LLM_CALL` (e limite de entrada), `_visual_script_max_tokens`, ou provedores no **hybrid LLM**.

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
3. Em **“Guia Visual de Cenas”**, clica em **“Gerar guia visual de cenas”** (a API pode fazer vários pedidos LLM em sequência para roteiros longos).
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
