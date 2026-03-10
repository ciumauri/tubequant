# Puter + Kit Viral — Guia de configuração

Integração do [Puter](https://puter.com) para geração de imagens de cena no Kit Viral (txt2img no frontend, sem chave de API tradicional no browser).

## 0. Como o TubeQuant usa o Puter

O frontend **não** usa chave de API no browser. O script oficial é carregado no layout:

- **Script:** `https://js.puter.com/v2/` (via `PuterInit` em `apps/web/components/puter-init.tsx`).
- **Opcional:** `NEXT_PUBLIC_PUTER_APP_ID` no `.env.local` para identificar seu app no dashboard e controlar domínios/créditos.

Não é obrigatório instalar o pacote `@heyputer/puter.js`; a tipagem está em `apps/web/lib/puter/puter.d.ts` e o código usa `window.puter` após o script carregar.

## 1. Onde pegar o acesso?

- Crie uma conta em [puter.com](https://puter.com) se ainda não tiver.
- No código, basta carregar o script (já feito pelo `PuterInit`). Não existe painel “Copy API Key” para o frontend.

## 2. Como o app identifica quem está usando?

- **Desenvolvimento (localhost):** ao chamar uma função (ex.: “Gerar imagem” numa cena), o Puter pode abrir um popup para você (desenvolvedor) autorizar o acesso.
- **Produção:** cada usuário usa a identidade dele no Puter. Se não estiver logado, o sistema pede login (gratuito) e os créditos são do usuário.

## 3. App ID (backend / controle centralizado)

Se quiser que o **seu backend** ou o **seu app** use um canal oficial (ex.: debitar da sua conta Puter, restringir domínios):

1. Acesse o dashboard em [puter.com](https://puter.com).
2. Crie um **New App** (ex.: TubeQuant-Viral-Kit).
3. Copie o **App ID** (formato UUID).
4. No projeto, crie/edite `apps/web/.env.local`:

```env
NEXT_PUBLIC_PUTER_APP_ID=seu-app-id-aqui
```

5. O componente `PuterInit` no layout chama `puter.setAppId(appId)` quando o script carrega. Sem essa variável, o Puter funciona no modo "browser" (login do usuário).

## 4. Onde está implementado no TubeQuant

| Item | Onde |
|------|------|
| Script Puter | `apps/web/app/layout.tsx` → `<PuterInit />` → carrega `https://js.puter.com/v2/` |
| setAppId | `PuterInit` chama `window.puter.setAppId(appId)` quando há `NEXT_PUBLIC_PUTER_APP_ID` |
| Templates por nicho | `apps/web/lib/puter/image-templates.ts` → `NICHE_CONFIGS` (curiosidades, negocios, terror, default) |
| ImageFactory | `apps/web/lib/puter/image-templates.ts` → `ImageFactory.generateScene(subject, niche, options)` |
| Botão "Gerar imagem" | Kit Viral → Guia Viral de Produção → coluna Ação (por cena) |
| Botão "Refazer cena" (🔄) | Ao lado de "Gerar imagem"; regera a mesma cena (nova imagem, URL copiada) |
| Cor do nicho na thumb | Card "Estratégia de Thumbnail" com borda esquerda na cor primária do nicho |

## 5. Prompts de ouro por nicho

- **Curiosidades / documentário:** estilo National Geographic, 8k, bokeh, cores vibrantes.
- **Negócios / sucesso:** luxo, minimalista, DALL·E 3, tons dourado/preto.
- **Terror / mistério:** atmosfera sombria, found footage, sombras e contraste.

O mapeamento nome do nicho → slug está em `nicheToSlug()`; os prompts e cores em `NICHE_CONFIGS`. A chamada ao Puter usa `quality: 'high'` por padrão.

### Texto na thumbnail (neon)

O Flux (Puter) lida bem com texto na imagem. Para incluir uma palavra ou frase na cena, use a opção `overlayText` no `ImageFactory.generateScene`:

```ts
await ImageFactory.generateScene('futuristic city', 'curiosidades', {
  aspect_ratio: '16:9',
  overlayText: 'SECRET',
})
```

Isso acrescenta ao prompt: `... with a large neon sign that says "SECRET" written in bold letters.`

## 6. Color branding (legendas / UI)

`ImageFactory.getNicheStyle(nicheName)` devolve `{ primary, secondary, accent, font }`. Use essa paleta para manter a identidade visual do vídeo:

- **Legendas:** cor do texto = `style.primary` (ex.: verde curiosidades, dourado negócios, vermelho terror).
- **Barras de progresso / fundos:** `style.secondary`.
- **Destaque / contraste:** `style.accent`.
- **Fonte:** `style.font` (Montserrat, Inter, Creepster conforme o nicho).

No Kit Viral isso já é usado na borda do card da thumbnail. Para um futuro player/editor de vídeo ou export de legendas, use o mesmo `getNicheStyle(kit.niche)` para aplicar as cores.

## 7. Checklist de implementação

- [x] Script puter.js v2 no layout
- [x] setAppId opcional via `NEXT_PUBLIC_PUTER_APP_ID`
- [x] NICHE_CONFIGS + ImageFactory em `lib/puter/image-templates.ts`
- [x] Botão "Gerar imagem" por cena no Guia Viral de Produção
- [x] Botão "Refazer cena" (🔄) ao lado de "Gerar imagem"
- [x] Borda do card de thumbnail com cor do nicho
- [x] quality 'high' e opção overlayText (texto na thumb) no ImageFactory
- [ ] (Opcional) Usar paleta do nicho no PDF do guia de produção
- [ ] (Opcional) Backend Node/Python com `@puter/sdk` e App ID para geração server-side

## 8. Refazer cena / gerar outra imagem

Na tabela do Guia Viral de Produção, cada linha com "B-Roll" tem:

- **Copiar prompt** — copia o texto do prompt.
- **Gerar imagem** — chama `ImageFactory.generateScene(prompt, kit.niche, { aspect_ratio: '16:9' })` via Puter; em sucesso, a URL da imagem é copiada e um toast confirma.
- **Refazer cena (🔄)** — regera a mesma cena (nova imagem); em sucesso, a nova URL é copiada.

Se o Puter não estiver disponível (script não carregou ou usuário não autorizou), o toast exibe que a geração falhou ou que o Puter não está disponível.
