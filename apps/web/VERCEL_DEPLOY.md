# Deploy no Vercel (monorepo)

Para o build funcionar, o Vercel precisa usar a pasta **apps/web** como raiz do projeto.

## Passos obrigatórios no Dashboard

1. Acesse **Vercel** → seu projeto **web** → **Settings** → **General**.
2. Em **Root Directory**:
   - Clique em **Edit**.
   - Digite: **`apps/web`**
   - Confirme com **Save**.
3. Em **Build & Development Settings**:
   - **Install Command:** deixe em branco (usa o padrão).
   - **Build Command:** deixe em branco (Next.js detectado em `apps/web`).
4. Salve as alterações.

## Como fazer o deploy

**Sempre** a partir da **raiz do repositório**. Não rode `vercel` de dentro de `apps/web`:

```bash
cd ~/Repositories/tubequant
vercel --prod --yes
```

Se você rodar de dentro de `apps/web`, o Vercel monta o caminho errado (`apps/web/apps/web`) e dá erro. Com Root Directory = `apps/web`, o deploy **tem** que ser feito da raiz do repo.

## Resumo

| Configuração     | Valor        |
|------------------|-------------|
| Root Directory   | `apps/web`  |
| Install Command  | (vazio)     |
| Deploy           | Da raiz: `cd .../tubequant && vercel --prod --yes` |
