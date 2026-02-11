# Deploy no Vercel

O app Next.js está em **apps/web**. O projeto no Vercel precisa usar essa pasta como raiz.

## Configuração (uma vez no Dashboard)

1. **https://vercel.com/ciumauris-projects/tubequant/settings**
2. **Root Directory:** `apps/web` (obrigatório)
3. **Install Command**, **Build Command**, **Output Directory:** deixe tudo em branco (padrão = npm + Next.js)

## Deploy

Da raiz do repo:

```bash
cd ~/Repositories/tubequant
vercel --prod --yes
```

O `apps/web/package.json` usa `file:../../packages/shared-types`; o npm do Vercel resolve isso quando o repositório inteiro está disponível (incluir arquivos fora do Root Directory costuma estar ligado por padrão).
