# Cloudflare Tunnel (cloudflared) para API TubeQuant

Quando o front está em **HTTPS** (ex.: Vercel) e a API está atrás de um **IP com certificado autoassinado**, o navegador pode bloquear a conexão (Mixed Content ou "Your connection is not private"). Uma solução é expor a API por um **Cloudflare Tunnel**, que gera uma URL **HTTPS válida** (ex: `https://xxx.trycloudflare.com`) sem precisar de domínio nem certificado no servidor.

## O que foi configurado no projeto

1. **Backend (API)**  
   - CORS aceita qualquer subdomínio `*.trycloudflare.com` além das origens em `CORS_ORIGINS`.  
   - Requisições **OPTIONS** (preflight) são respondidas pelo `CORSMiddleware`.  
   - No `.env` da API você pode definir `CORS_ORIGINS` incluindo a URL do front (ex.: Vercel) e, se quiser, a URL do túnel.

2. **Frontend**  
   - A base URL da API vem de **`NEXT_PUBLIC_API_URL`** (ou `NEXT_PUBLIC_SERVER_URL`).  
   - Em falha de rede (SSL/certificado/Mixed Content), o console exibe uma mensagem orientando o uso do túnel e da variável de ambiente.

3. **Script no servidor**  
   - `scripts/start-cloudflare-tunnel.sh` instala o `cloudflared` (se não existir), inicia um túnel para a porta **8002** e grava o log (e a URL gerada) em **`tunnel.log`**.

## Uso no servidor

Na máquina onde a API está rodando (ex.: na porta 8002):

```bash
cd /opt/repositories/tubequant   # ou o diretório do projeto
./scripts/start-cloudflare-tunnel.sh
# Porta padrão é 8002. Para outra: ./scripts/start-cloudflare-tunnel.sh 8080
```

O script:

- Instala o `cloudflared` em `/usr/local/bin` se não estiver instalado.
- Sobe o túnel em **background** e grava a saída em **`tunnel.log`**.
- Tenta detectar a URL `https://xxx.trycloudflare.com` no log e imprime no terminal.
- Salva o PID em **`tunnel.pid`** para você poder encerrar depois: `kill $(cat tunnel.pid)`.

Para ver o log em tempo real:

```bash
tail -f tunnel.log
```

**Como saber a URL atual do túnel** (útil depois de reiniciar o túnel):

```bash
# No servidor
cd /opt/repositories/tubequant && ./scripts/tunnel-url.sh
```

Ou da sua máquina:

```bash
ssh deploy@64.23.143.175 "cd /opt/repositories/tubequant && ./scripts/tunnel-url.sh"
```

O script lê a URL em `tunnel.log` e imprime só o endereço (ex.: `https://xxx.trycloudflare.com`). Use essa URL em `NEXT_PUBLIC_API_URL` na Vercel.

## Frontend (Vercel)

Depois de obter a URL do túnel (ex.: `https://abc123.trycloudflare.com`):

1. No projeto do front (Vercel), defina a variável de ambiente:
   - **Nome:** `NEXT_PUBLIC_API_URL`  
   - **Valor:** `https://abc123.trycloudflare.com` (sem barra no final)

2. Faça um novo deploy para a variável ser aplicada.

O front passará a usar essa URL para todas as chamadas à API, com HTTPS válido e sem erro de certificado.

## Observações

- **Quick Tunnel** (o que o script usa) gera uma URL **temporária**; ao reiniciar o `cloudflared`, a URL pode mudar. Para URL fixa, use um túnel nomeado e domínio no Cloudflare.
- O túnel encaminha tráfego para `http://127.0.0.1:8002`. Garanta que a API (ou o Nginx que faz proxy para ela) esteja escutando nessa porta no **mesmo host** onde o script roda.
- Para rodar o túnel de forma persistente (reinício do servidor), use systemd ou um supervisor; o script atual apenas inicia em background na sessão atual.
