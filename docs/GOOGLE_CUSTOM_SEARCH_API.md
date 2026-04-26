# Google Custom Search JSON API — pesquisa de imagens no TubeQuant

O TubeQuant expõe **`GET /api/custom-search/images`** (autenticado com JWT), que encaminha pedidos à [Custom Search JSON API](https://developers.google.com/custom-search/v1/using_rest) com **`searchType=image`**.

Referência REST: [cse.list](https://developers.google.com/custom-search/v1/reference/rest/v1/cse/list).

---

## 1. Configurar o Programmable Search Engine

1. Abra [Programmable Search Engine — criar](https://programmablesearchengine.google.com/controlpanel/create).
2. Em **Sites a pesquisar**, escolha **Pesquisar na web inteira** (ou o que fizer sentido para o produto).
3. Ative **Pesquisa de imagem** nas opções do motor.
4. Após criar o motor, copie o **ID de motor de pesquisa** (valor do parâmetro **`cx`** nas chamadas à API).

---

## 2. Chave de API (Google Cloud)

1. No [Google Cloud Console](https://console.cloud.google.com/), crie ou selecione um projeto.
2. **APIs e serviços** → **Biblioteca** → ative **Custom Search API**.
3. **Credenciais** → **Criar credenciais** → **Chave de API** (restrinja por API «Custom Search API» em produção).

---

## 3. Variáveis de ambiente (TubeQuant)

No `.env` da API (ou secrets do host):

```env
GOOGLE_CUSTOM_SEARCH_API_KEY=sua_chave_aqui
GOOGLE_CUSTOM_SEARCH_ENGINE_ID=cx_do_painel_programmable_search
```

Exemplo em [apps/api/.env.example](../apps/api/.env.example).

Se uma das variáveis estiver vazia, o endpoint responde **503** com mensagem a indicar que a integração não está configurada.

---

## 4. Uso do endpoint

| Método | Rota | Auth |
|--------|------|------|
| `GET` | `/api/custom-search/images` | Bearer JWT (`Authorization: Bearer <token>`) |

### Parâmetros de query (principais)

| Parâmetro | Obrigatório | Descrição |
|-----------|-------------|-----------|
| `q` | Sim | Texto da pesquisa (1–500 caracteres). |
| `num` | Não | Número de resultados, **1–10** (predefinição 10). |
| `start` | Não | Índice base 1 do primeiro resultado (paginação; ver documentação Google). |
| `safe` | Não | Ex.: `active` ou `off`. |
| `imgSize` | Não | Mapeado para `imgSize` da API (ex.: `large`, `xlarge`). |
| `imgType` | Não | Ex.: `face`, `clipart`, `lineart`, `stock`, `animated`. |
| `imgColorType` | Não | `color`, `gray`, `mono`. |
| `fileType` | Não | Ex.: `jpg`, `png`, `gif`, … |
| `rights` | Não | Filtro de licença quando aplicável (ex.: `cc_publicdomain`). |

A resposta é o **JSON tal como devolvido pela Google** (`items`, `searchInformation`, `queries`, etc.). Cada item de imagem costuma incluir `title`, `link`, `displayLink`, `image` (`thumbnailLink`, `width`, `height`, …).

### Exemplo

```http
GET /api/custom-search/images?q=aurora+boreal+norway&num=10&start=1
Authorization: Bearer <access_token>
```

---

## 5. Quotas e custos

- A documentação oficial indica **100 consultas de pesquisa por dia** no escalão gratuito.
- Acima disso é necessário **faturamento** no Google Cloud; pedidos adicionais são tipicamente da ordem de **5 USD por 1000 consultas**, até limites diários superiores (confirmar valores actuais na documentação e no consola de faturação).

Planeie cache no cliente ou no backend se o tráfego for alto.

---

## 6. Segurança

- O endpoint **exige utilizador autenticado**; a chave da API fica apenas no servidor.
- Restrinja a chave no Google Cloud (HTTP referrers / IPs / só Custom Search API) para reduzir abuso se a chave vazar.
