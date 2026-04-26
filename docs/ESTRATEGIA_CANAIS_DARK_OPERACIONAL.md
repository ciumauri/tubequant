# Estratégia operacional — canais «dark» / faceless no YouTube

Este documento traduz padrões observados em canais que crescem e monetizam rápido para **o que o TubeQuant já faz** e para a opção **`local_stock_hybrid`** (mistura stock + imagem por cena).

Não é garantia de resultado na plataforma YouTube: é um guia de **produção** e de **configuração técnica** alinhado ao motor de render do repositório.

---

## 1. Misturar origens visuais (stock + IA ou stock + URLs)

**Por que ajuda**

- Varia textura visual (B-roll real vs. ilustração/IA), o que tende a segurar atenção mais tempo do que um único «look» repetido.
- Em revisões automatizadas, um vídeo só com o mesmo tipo de asset pode parecer mais «template»; a mistura aproxima o resultado de um fluxo manual com mais passos.

**No TubeQuant**

| Modo | Onde configurar | Comportamento |
|------|-----------------|---------------|
| Só imagens (Ken Burns) | `VIDEO_RENDER_STRATEGY=local` (admin: **Local**) | Baixa cada `src` do JSON e monta o vídeo com zoom/pan. |
| Só clipes stock | `VIDEO_RENDER_STRATEGY=local_stock` | Por cena, pesquisa Pexels / Pixabay / Vecteezy (conforme admin e `.env`) usando `stock_query` / `b_roll_prompt`. |
| **Híbrido por cena** | `VIDEO_RENDER_STRATEGY=local_stock_hybrid` | Com **narração** (áudio mestre): cenas **ímpares** (1, 3, 5…) usam **stock**; cenas **pares** (2, 4, 6…) usam **imagem** do JSON (`src`: URL pública ou `/api/llm/generated-image/...`). |

Aliases aceites para a estratégia híbrida: `local_stock_hybrid`, `stock_hybrid`, `hybrid`, `local_stock_mixed`.

**Requisitos**

- Mesmas credenciais/fontes que `local_stock` (ver [STOCK_VIDEO_PIPELINE.md](./STOCK_VIDEO_PIPELINE.md) e painel Admin → Stock / Vídeo).
- Para cenas **pares**, `src` tem de ser uma imagem válida para o worker (o Kit Viral deve ter pré-visualização / URL alinhada ao índice da cena).
- **Sem ficheiro de narração**, o worker regista aviso e cai em **só stock** em todas as cenas (o híbrido sincronizado depende do áudio).

**Filtro «só vídeo IA» em stock** (`stock_broll_ai_only`)

- Continua a aplicar-se às pesquisas stock nas cenas ímpares. Para misturar «look real» de biblioteca com IA, pode desactivar o filtro ou combinar Pixabay/Vecteezy em modo IA-only conforme a sua política de conteúdo.

---

## 2. Estilo visual consistente por nicho

**Ideia**

- Nicho muito específico (ex.: um único universo de anime, documentário histórico em P&B): o público reconhece o canal pelo **look** coerente.
- Nicho mais amplo (mistério, finanças, curiosidades): a **variação** controlada (ponto 1) costuma funcionar melhor.

**No TubeQuant**

- **Coerência**: prompts de imagem / `stock_query` em inglês estáveis, paleta e composição guiados no roteiro visual (Kit Viral / guia de cenas).
- **Orientação**: `resolution` do grupo (`full-hd` 16:9 vs. layout vertical se o pipeline usar 1080×1920 nos assets).
- Não há hoje um «preset de cor» global na API; o controlo é por **prompt** e por escolha de assets.

---

## 3. Volume e constância (cadência)

**Observação de mercado**

- Canais que explodiram em janelas curtas tendem a publicar **várias vezes por semana** de forma sustentada (ex.: referência comum de **≥ 4 vídeos/semana**), em vez de picos seguidos de silêncio.

**No TubeQuant**

- O produto **não** publica sozinho no YouTube: a cadência é **operacional** (equipa, agendador, YouTube Studio).
- O worker `workers` no Docker corre a cada **2h** (scraper, analyzer, recommender, `content_planner`) — isso é **inteligência/planos**, não frequência de upload.
- Para planear **4 vídeos/semana**, use o módulo de planos / Kit por dia de lançamento e mantenha fila de renders dentro dos limites de CPU/RAM do `video_worker` (ver comentários em `docker-compose.yml` sobre `VIDEO_GENERATION_*_TIME_LIMIT` e OOM).

---

## 4. Resumo: mapeamento rápido

| Objetivo | Ação no TubeQuant |
|----------|-------------------|
| Misturar stock + imagens IA/URL num só vídeo | Admin → vídeo: `local_stock_hybrid` + narração + JSON com `stock_query` nas cenas ímpares e `src` real nas pares. |
| Só biblioteca stock | `local_stock`. |
| Só slides de imagens | `local`. |
| B-roll Meta (vídeo por cena) | Estratégia `local` ou `local_stock` conforme o Kit; clipes `type: video` no JSON. |

---

## 5. Referências de código

- Alternância ímpar/par: `hybrid_scene_uses_stock_clips` em `apps/api/app/video/infrastructure/moviepy_stock_broll.py`.
- Motor híbrido sincronizado: `build_videos_from_groups_stock_hybrid_synced_audio` no mesmo ficheiro.
- Estratégia e fila: `VideoRenderStrategy.LOCAL_STOCK_HYBRID`, `generate_video_from_json_use_case.py`, `video_tasks.py`, `video_renderer.py`.
- Contrato JSON: [VIDEO_GENERATION_JSON.md](./VIDEO_GENERATION_JSON.md).
