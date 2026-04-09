# Cloudflare Image Worker (TubeQuant)

API de geração de imagens com **Workers AI** (até ~100k chamadas/dia no free tier). Baseado em [syednomishah/cloudflare-image-worker](https://github.com/syednomishah/cloudflare-image-worker).

## Instalação (já feito no repo)

```bash
cd workers/cloudflare-image
npm install
```

O Wrangler fica em `node_modules`; use `npm run deploy` e `npm run secret`.

## 1. Criar a API Token (Cloudflare) — uma vez

O worker **é criado na Cloudflare** quando você roda `npm run deploy` (não precisa criar manualmente no dashboard). Para isso, crie um **API Token**:

1. **Account API tokens:** https://dash.cloudflare.com/profile/api-tokens → **Create Token**.
2. Use o template **“Edit Cloudflare Workers”** (permite criar e publicar workers).
3. Nome sugerido: **TubeQuant-AI**.
4. **Não preencha** Client IP Address Filtering nem TTL (para a chave não expirar e funcionar em qualquer servidor).
5. Clique em **Continue to summary** e confira que aparece pelo menos:
   - **Workers Scripts** → **Edit** (obrigatório para `deploy` e `secret put`; sem isto → **erro 10000** em `/workers/services/...`)
   - **Workers AI** → **Edit** (geração de imagem no worker)
   - **Account** → **Workers Scripts** ou equivalente na conta certa (`4f126eda…` ou a tua)
6. **Create Token**.
7. **CUIDADO:** o token aparece **só uma vez**. Guarde no `.env` como **`CLOUDFLARE_API_TOKEN`** ou **`CLOUDFLARE_API_KEY`**.

**Erro `10000` em `.../workers/services/tubequant`:** o token **não** tem permissão de escrita em Workers. Tokens só com **Workers AI** ou só leitura **não** chegam — crie um token novo com **Workers Scripts: Edit** (use o template **Edit Cloudflare Workers** e não remova essa permissão).

**Erro `9106` em `/memberships`:** defina `account_id` no `wrangler.toml` (já vem preenchido no repo para uma conta; ajuste ao teu ID se precisares).

**Alternativa sem API token:** `npx wrangler login` (OAuth no browser) e depois `npm run deploy:raw` e `npx wrangler secret put CLOUDFLARE_IMAGE_WORKER_API_KEY` (não uses `CLOUDFLARE_API_TOKEN` no ambiente nessa sessão, ou o Wrangler prefere o token e ignora o login).

Sem esse token no `.env`, o `npm run deploy` não consegue **criar o worker** na Cloudflare.

## 2. Criar o worker na Cloudflare (deploy)

O comando abaixo **cria o worker** na sua conta (na primeira vez) e publica o código. A URL sai no final.

```bash
npm run deploy
```

Anote a URL (ex: `https://tubequant-image-worker.<sua-conta>.workers.dev`) e coloque em `CLOUDFLARE_IMAGE_WORKER_URL` no `.env` da API.

**Se o token continuar dando 9106:** use login no navegador (não precisa de token no .env): `npx wrangler login` e depois `npm run deploy:raw`.

## 3. Definir a API key do worker (secret)

No `.env` defina `CLOUDFLARE_IMAGE_WORKER_API_KEY` (uma string segura). Depois:

```bash
npm run secret
```

O script lê esse valor do `.env` e grava no worker. A sua API usará esse mesmo valor no header `Authorization: Bearer ...` ao chamar o worker.

## Se HTTPS der 302 (Cloudflare Access)

Se ao chamar o worker em **HTTPS** a resposta for **302** para uma página de login (Cloudflare Access), o worker está atrás do Zero Trust. A API não consegue passar — é preciso liberar o hostname do worker.

**No dashboard (resolver em ~1 min):**

1. Abra **Zero Trust** (ou **Cloudflare Dashboard** → **Zero Trust**): https://one.dash.cloudflare.com  
2. Menu **Access** → **Applications**.  
3. Procure uma aplicação cujo hostname seja **tubequant-image-worker.suporte-tubequant.workers.dev** (ou o seu `*.workers.dev`).  
4. **Opção A:** Exclua essa aplicação (Remove/Delete) para o worker ficar público e aceitar só o `Authorization: Bearer` do worker.  
5. **Opção B:** Edite a aplicação → **Policies** → adicione uma regra **Bypass** para “Service Token” ou para o IP/origem da sua API, se quiser manter Access em outros serviços.

Para listar as aplicações Access (e achar a que protege o worker): `bash list-access-apps.sh` (token no .env com permissão Access).

Depois disso, chamadas em HTTPS com `Authorization: Bearer CLOUDFLARE_IMAGE_WORKER_API_KEY` devem retornar 200 (e a imagem).

## Habilitar Workers AI

No dashboard da Cloudflare: **Workers & Pages** → **AI** → ativar Workers AI (free tier).

O `wrangler.toml` deste repo já inclui:

```toml
[ai]
binding = "AI"
```

**Obrigatório:** depois de qualquer alteração no `wrangler.toml`, rode `npm run deploy` de novo. Se o worker foi publicado **antes** de existir o bloco `[ai]`, o deploy antigo **não** tem `env.AI` — sintoma típico no log da API: `Cannot read properties of undefined (reading 'run')` (erro 500 vindo do worker).

Sem o binding de AI e sem ativar o Workers AI, o worker retornará erro ao gerar imagens.

## Uso

```bash
curl -X POST "https://<seu-worker>.workers.dev" \
  -H "Authorization: Bearer SUA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "A monkey riding a bike"}' \
  --output image.jpg
```

No TubeQuant, configure no backend (`.env` da API):

- `CLOUDFLARE_IMAGE_WORKER_URL=https://<seu-worker>.workers.dev`
- `CLOUDFLARE_IMAGE_WORKER_API_KEY=SUA_API_KEY`

O endpoint `POST /api/llm/generate-image` passará a usar este worker quando essas variáveis estiverem definidas.

## Modelos

No `worker.js` o modelo padrão é `@cf/stabilityai/stable-diffusion-xl-base-1.0`. Outros disponíveis (comentar no código):

- `@cf/blackforestlabs/ux-1-schnell`
- `@cf/bytedance/stable-diffusion-xl-lightning`
- `@cf/lykon/dreamshaper-8-lcm`
