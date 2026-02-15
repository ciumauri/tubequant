# Categoria vs Nicho no TubeQuant

## Resumo

| | **Categoria (YouTube)** | **Nicho (Sistema)** |
|---|------------------------|----------------------|
| **O que é** | Classificação fixa da API do YouTube (~15 opções) | Segmento específico de mercado onde o canal/vídeo atua |
| **Origem** | YouTube Data API (`categoryId` / `videoCategoryId`) | Processamento do sistema (tags, títulos, descrição) ou definição do usuário |
| **Exemplo** | "Education" (ID 27) | "Finanças Pessoais", "Review de Hardware", "Criptomoedas" |
| **Precisão** | Baixa (genérica) | Alta (específica) |
| **Uso no sistema** | Filtros básicos, referência; tabela `youtube_categories` | **CPM, recomendações, estimativa de ganhos** — é o nicho que define o CPM |
| **Onde fica** | `Channel.youtube_category_id` (FK para tabela de referência) | `UserChannel.category` (nicho que o usuário/sistema associa ao canal); `CPMConfig.niche`; tabela `niches` (Starter AI) |

---

## Categoria (YouTube)

- **Fonte:** API oficial do YouTube. Poucas opções (ex.: 1=Film & Animation, 10=Music, 20=Gaming, 27=Education).
- **Uso:** Filtros gerais, saber “o que o YouTube diz” sobre o canal/vídeo. **Não** deve ser a base do cálculo de CPM, porque dentro de "Education" há desde física quântica (CPM alto) até tutorial de brigadeiro (CPM baixo).
- **No banco:** Tabela de referência `youtube_categories` (ID + nome). O canal pode ter `youtube_category_id` apontando para essa tabela quando os dados vêm da API.

---

## Nicho (Sistema)

- **Fonte:** Inteligência do sistema (análise de tags/títulos/descrição) ou rótulo que o usuário dá ao canal (ex.: "Tecnologia", "Finanças").
- **Uso:** **CPM mapping**, recomendações de conteúdo, planos de conteúdo. O CPM deve ser configurado e consultado por **nicho**, não por categoria YouTube.
- **No banco:**
  - **UserChannel.category** — nicho que o usuário (ou o sistema) associa ao canal. Comentário no código: “nicho do usuário” / segmento para esse canal.
  - **CPMConfig.niche** — nicho usado para CPM por país (ex.: "financas", "tecnologia").
  - **niches / subniches** — nichos curados do Starter AI (recomendações, planos).

---

## Regra prática

- **Categoria** = “gaveta” do YouTube (dado de entrada, referência).
- **Nicho** = “público-alvo” real (o que importa para CPM e recomendações).

Ao corrigir ou adicionar features, manter sempre:
- **youtube_category_id** (ou equivalente) = categoria da API.
- **nicho / system_niche / UserChannel.category** = segmento para negócio (CPM, insights, recomendações).

---

## Próximos passos (opcional)

- **Channel.youtube_category_id:** a API `channels.list` não retorna categoryId; ele existe por vídeo (`videos.list` → snippet.categoryId). Para preencher o canal, um job pode rodar sobre os vídeos do canal, obter a categoria mais frequente e atualizar `channels.youtube_category_id`. Até lá, o campo fica null e o sistema continua usando **nicho** (UserChannel.category) para CPM.
