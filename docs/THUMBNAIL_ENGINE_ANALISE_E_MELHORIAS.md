# Análise: Motor de Thumbnails (GPT) vs TubeQuant atual

Comparação do que o GPT sugeriu com o que já existe no projeto e o que pode ser implementado.

---

## O que já existe no TubeQuant

| Recurso | Onde | Observação |
|--------|------|------------|
| **Conceito visual (1 por vez)** | `llm.py`: `_extract_visual_context_from_script`, `_fallback_visual_from_title` | LLM extrai **uma** frase EN do roteiro ou do título. Não gera múltiplas ideias. |
| **Builder de prompt** | `image_service.py`: `build_thumbnail_prompt_free`, `build_thumbnail_prompt_pro` | Estilo: cinematic, high contrast, central visual, depth of field, bokeh, rim lighting, 8k, ZERO text. |
| **Geração de imagem** | Motor E: Gemini Pro (Nano Banana) / Cloudflare Worker | Uma thumb por request; overlay de texto opcional (PIL Safe Zone). |
| **Histórico / Galeria** | `ThumbnailHistory`, `thumbnail-history` por `project_id` | Galeria de Versões no Kit Viral mostra thumbs já geradas (não “ideias” pré-geração). |
| **CTR pós-geração** | Motor G: `predict-ctr` (Gemini Vision) | Nota 0–100, pontos fortes, sugestão. Já é um “ranking” da thumb **depois** de gerada. |
| **Fluxo assíncrono** | `generate-thumbnail-async`, `image-task-status` | Geração em background com progresso. |

---

## O que o GPT sugeriu e nós não temos (ou temos diferente)

| Sugestão GPT | Situação no TubeQuant | Ação possível |
|--------------|------------------------|----------------|
| **Múltiplas variações por vídeo (5–20)** | Geramos 1 thumb por vez; Galeria = histórico de gerações, não “N ideias”. | **Novo:** endpoint que retorna N **ideias** (subject, action, emotion) + prompt por ideia; usuário escolhe qual gerar. |
| **Gerador de ideia visual (SUBJECTS, ACTIONS, EMOTIONS)** | Usamos LLM para **uma** ideia a partir do roteiro/título. | **Novo:** módulo com listas heurísticas (como no GPT) ou LLM “gere 5 ideias diferentes”; combinar com nosso prompt builder. |
| **Builder de prompt com “Central visual: X + action”** | Já temos “Central Visual: {context}”; não temos “action” explícito. | **Melhoria:** incluir action/emotion no prompt (ex.: “exploding open”, “glowing”) quando vier de ideia gerada. |
| **CTR Heuristics no prompt** | Temos “high contrast, viral style”; não temos lista de elementos (explosion, transformation, etc.). | **Melhoria:** lista `CTR_ELEMENTS` e incluir 1 no prompt ou como hint. |
| **Ranking de thumbnails (contraste, emoção, ação)** | Motor G ranqueia **imagem gerada** (Vision). | **Opcional:** ranking **pré-geração** das ideias (heurística: tem ação? emoção? elemento CTR?) para ordenar as variações. |
| **Thumbnail Intelligence Engine** | Não temos. | Fase futura (aprender padrões de thumbs virais). |
| **Estrutura DDD (domain/thumbnail, application/thumbnail)** | Tudo em `llm.py` + `image_service.py`. | **Opcional:** extrair para `app/thumbnail/` ou `app/domain/thumbnail/` para clareza; não obrigatório para as melhorias. |

---

## Decisões e prioridades

1. **Gerador de variações de ideias (sem gerar imagem)**  
   - **Endpoint:** `POST /api/llm/thumbnail-ideas` (body: `title`, `niche`, `count=5`) ou `GET ...?count=5`.  
   - **Resposta:** lista de `{ idea: { main_subject, action, emotion }, prompt: string }`.  
   - **Implementação:** novo módulo (ex.: `app/services/thumbnail_idea_service.py`) com listas SUBJECTS/ACTIONS/EMOTIONS (como GPT) **ou** LLM “gere N ideias visuais diferentes para este título/nicho”.  
   - **Front:** no Kit Viral, botão “Gerar ideias de thumb” → chama endpoint → exibe N cards (ideia + prompt); usuário clica “Usar esta” e segue para o fluxo atual de geração (uma thumb por ideia escolhida).

2. **CTR elements no prompt**  
   - Adicionar em `image_service.py` constante `CTR_ELEMENTS` e, ao montar o prompt (ou em um “modo variações”), incluir um elemento (ex.: “dramatic explosion”, “glowing energy”) quando fizer sentido.  
   - Pode ser opcional por parâmetro no request (ex.: `use_ctr_hints: bool`).

3. **Manter compatibilidade**  
   - O fluxo atual (conceito do roteiro/título + uma thumb) continua igual.  
   - O novo fluxo “ideias” é **adicional**: usuário pode “Gerar ideias” → escolher uma → “Gerar thumbnail” com essa ideia como `thumbnail_concept_used`.

4. **Ranking pré-geração (opcional)**  
   - Função que pontua cada “idea” (ex.: +1 se tem action, +1 se emotion, +1 se subject em lista “viral”).  
   - Ordenar a lista de variações por essa pontuação antes de retornar.

5. **DDD**  
   - Podemos introduzir `app/thumbnail/` (ou `domain/thumbnail/`) quando implementarmos o gerador de ideias e o use case “generate thumbnail variations”. Não é pré-requisito para o endpoint de ideias.

---

## O que foi implementado (Thumbnail Prompt Engine)

Foi implementado o **Thumbnail Prompt Engine** em DDD, com pequenas diferenças em relação ao plano original:

| Planejado no doc | Implementado |
|------------------|--------------|
| Endpoint `POST /api/llm/thumbnail-ideas` | **`POST /api/thumbnails/generate`** (router em `app/api/thumbnail.py`). |
| Listas SUBJECTS + ACTIONS + EMOTIONS separadas | **`VISUAL_HOOKS`**: lista de frases completas (object + action), ex.: "a vault exploding with gold coins". |
| Resposta: idea + prompt | **Resposta:** `video_title` + `thumbnails[]` com **visual_hook**, **image_prompt**, **text_overlay** (sugestões de overlay adicionadas). |
| Serviço em `thumbnail_idea_service.py` | **Domain** em `app/thumbnail/domain/`: visual_hooks, overlay_generator, prompt_builder, variation_generator. |
| — | **Application:** `GenerateThumbnailVariationsUseCase` em `app/thumbnail/application/`. |
| — | **Modelos:** `ThumbnailRequest` (video_title, niche?, variations), `ThumbnailPrompt` (Pydantic). |

**Estrutura final:** `app/thumbnail/domain/`, `app/thumbnail/application/`, `app/api/thumbnail.py`, `tests/test_thumbnail_api.py`. **Uso:** front chama `POST /api/thumbnails/generate` com `video_title` e `variations`, exibe as N variações e ao escolher uma envia para Motor E (generate-thumbnail) com o overlay.  
---

## Ainda não implementado (opcional)

- **CTR_ELEMENTS no prompt:** constante com elementos (explosion, transformation, etc.) e inclusão no prompt; pode ser adicionada em `app/thumbnail/domain/prompt_builder.py` ou em `image_service.py`.
- **Ranking heurístico das ideias:** pontuar variações (ação, emoção, simplicidade) e ordenar antes de retornar.
- **Botão no front "Gerar ideias de thumb":** no Kit Viral, chamar o novo endpoint, exibir cards e "Usar esta" → fluxo atual de geração com a ideia escolhida.
- **Thumbnail Intelligence Engine:** fase futura (aprender padrões de thumbs virais).

Ref.: **docs/MOTOR_E_THUMBNAIL_HYBRID.md**, **docs/IMAGE_ASYNC_FLOW.md**, **app/services/image_service.py**, **app/api/llm.py**, **app/thumbnail/**.
