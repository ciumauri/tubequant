# Motor F: Scene Visualizer (Engenharia de Roteiro Visual)

O **Motor F** gera um **Guia de Cenas** cronológico a partir do roteiro de áudio: para cada ~15–20 segundos de conteúdo, a IA descreve o que deve aparecer na tela em formato de prompt para Midjourney ou DALL·E. Isso fecha a lacuna entre “o que a voz diz” e “o que o editor coloca no vídeo”.

---

## Objetivo

Em vídeos Dark Tech/Global de alta retenção, o roteiro de áudio sozinho não basta — é preciso **direção de arte** alinhada ao áudio. O Motor F não gera imagens (evitando custo de API); ele gera **prompts cronológicos** que o usuário cola no Midjourney, Leonardo.ai ou DALL·E.

- **Sincronia:** a cada 15–20s de áudio, uma nova cena.
- **Lógica visceral:** se o áudio fala de “caos/erro”, o prompt descreve telas com erro, códigos vermelhos; se fala de “sucesso”, data center limpo, luzes neon.
- **Estilo:** 8k, cinematic lighting, dramatic contrast, photorealistic, dark tech aesthetic / unreal engine 5 render.

---

## Backend

### Endpoint

**POST** `/api/llm/generate-visual-script`

- **Body:** `VisualScriptRequest` → `{ "script": "roteiro completo de áudio (texto)" }`
- **Resposta:** `VisualScriptResponse` → `{ "scenes": [ { "timestamp_estimated", "audio_segment", "scene_prompt_en" }, ... ] }`

### Schemas (Pydantic)

- **VisualScriptRequest:** `script: str` (mín. 50 caracteres).
- **VisualSceneItem:**  
  - `timestamp_estimated`: ex. `"0:00-0:15"`, `"0:30-0:45"`  
  - `audio_segment`: resumo em uma linha do que a voz diz  
  - `scene_prompt_en`: prompt em inglês para imagem (Midjourney/DALL·E)
- **VisualScriptResponse:** `scenes: List[VisualSceneItem]`

### Prompt (LLM)

A IA recebe instruções para:

- Quebrar o script em blocos de **15–20 segundos**.
- Para cada bloco, retornar **timestamp_estimated**, **audio_segment** (resumo) e **scene_prompt_en** (descrição visual em inglês).
- Incluir no prompt de imagem: *8k resolution, cinematic lighting, dramatic contrast, photorealistic* e variar o clima (caos → telas com erro; solução → cenários limpos/neon).

A saída esperada é um **JSON array** de objetos; o backend faz parse (incluindo remoção de bloco ```json) e normaliza os campos.

### Arquivo

- `apps/api/app/api/llm.py`: schemas `VisualSceneItem`, `VisualScriptRequest`, `VisualScriptResponse`; constante `VISUAL_SCRIPT_SYSTEM`; função `_parse_visual_scenes_from_llm`; endpoint `generate_visual_script`.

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
