# Deploy em produção: Nginx, SSL e frontend (passo a passo)

Este documento descreve o que foi implementado no TubeQuant para produção no servidor compartilhado (64.23.143.175) e serve como guia para futuras implementações ou réplicas em outros ambientes.

---

## 1. Visão geral da arquitetura

No servidor convivem vários projetos. O **Nginx que escuta nas portas 80 e 443** é o do projeto **gameprophet** (container `nginx`). Ele atua como reverse proxy único para todos os serviços que precisam de HTTPS:

| Destino                         | Container de destino        | Observação                    |
|---------------------------------|----------------------------|-------------------------------|
| `api.registraae.com` (HTTPS)    | `photo-events-nginx:80`    | Photo Events                  |
| `api.gameprophet.com.br` (HTTPS)| `backend:4000`             | GameProphet                   |
| **IP 64.23.143.175** (HTTPS)    | `tubequant-nginx:80`       | TubeQuant (sem domínio)       |
| `api.tubequant.com.br` (HTTPS)  | `tubequant-nginx:80`       | TubeQuant (se usar domínio)   |

O TubeQuant tem seu próprio container **tubequant-nginx** (portas **8002** HTTP e **8444** HTTPS no host), mas o tráfego “oficial” em HTTPS chega pela porta **443** do Nginx do gameprophet, que faz proxy para `tubequant-nginx:80`.

- **HTTPS (recomendado):** `https://64.23.143.175` → Nginx gameprophet (SSL) → tubequant-nginx:80 → API.
- **HTTP direto (apenas desenvolvimento/teste):** `http://64.23.143.175:8002` → tubequant-nginx:80 → API.

---

## 2. O que foi feito (resumo)

1. Inclusão do serviço **nginx** no `docker-compose.tubequant.yml` (padrão photo-events).
2. Configuração do Nginx do TubeQuant em `nginx/` (nginx.conf, conf.d, certbot).
3. Conexão do container **nginx** do gameprophet à rede do TubeQuant para resolver `tubequant-nginx`.
4. Criação de **certificado SSL autoassinado** para o IP (64.23.143.175) e configuração no Nginx do gameprophet para HTTPS no IP.
5. Configuração opcional para domínio (ex.: api.tubequant.com.br) com exemplo de conf e certificado.
6. Ajuste do **frontend** para usar `https://64.23.143.175` (porta 443) em produção em vez de `http://64.23.143.175:8002`.

---

## 3. Passo a passo para futuras implementações

### 3.1 Pré-requisitos no servidor

- Docker e Docker Compose.
- Projeto gameprophet rodando com Nginx nas portas 80/443.
- Acesso SSH ao servidor (ex.: usuário `deploy`).
- Certbot instalado (opcional; para certificados Let's Encrypt com domínio).

### 3.2 Conectar o Nginx do gameprophet à rede do TubeQuant

Para o Nginx do gameprophet fazer proxy para o TubeQuant, ele precisa estar na mesma rede Docker:

```bash
ssh deploy@SEU_SERVIDOR "docker network connect tubequant_tubequant-network nginx"
```

(Substitua `SEU_SERVIDOR` pelo IP ou hostname.)

### 3.3 Deploy do TubeQuant (código + containers)

O repositório já inclui o serviço `nginx` no `docker-compose.tubequant.yml`. No servidor:

```bash
# Enviar código (ex.: rsync ou git pull, conforme seu fluxo)
rsync -avz --delete --exclude='.git' --exclude='node_modules' --exclude='.env' \
  ./ deploy@SEU_SERVIDOR:/opt/repositories/tubequant/

# No servidor
ssh deploy@SEU_SERVIDOR "cd /opt/repositories/tubequant && docker compose -f docker-compose.tubequant.yml up -d --build"
```

Confirme que os containers `tubequant-nginx`, `tubequant-api`, etc. estão rodando e que `http://SEU_SERVIDOR:8002/health` responde.

### 3.4 Certificado SSL para uso por IP (sem domínio)

Como o **Let's Encrypt não emite certificados para IP**, use certificado **autoassinado** para o IP. No servidor, com o projeto gameprophet no mesmo host:

```bash
cd /opt/repositories/gameprophet

docker run --rm -v "$(pwd)/docker-data/certs:/certs" alpine sh -c "
  apk add --no-cache openssl
  mkdir -p /certs/live/64.23.143.175
  openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
    -keyout /certs/live/64.23.143.175/privkey.pem \
    -out /certs/live/64.23.143.175/fullchain.pem \
    -subj \"/CN=64.23.143.175\" \
    -addext \"subjectAltName=IP:64.23.143.175\"
"
```

Substitua `64.23.143.175` pelo IP do seu servidor, se for outro.

### 3.5 Configuração do Nginx do gameprophet para o IP

É necessário um arquivo de configuração no `conf.d` do gameprophet que:

- Escute em `80` e `443` para o `server_name` igual ao IP.
- Use os certificados criados no passo anterior.
- Faça `proxy_pass` para `http://tubequant-nginx:80`.

Exemplo de conteúdo (ajuste o IP se necessário):

```nginx
# HTTPS no IP do servidor (certificado autoassinado)
server {
    listen 80;
    server_name 64.23.143.175;
    return 301 https://$server_name$request_uri;
}
server {
    listen 443 ssl;
    http2 on;
    server_name 64.23.143.175;
    ssl_certificate /etc/letsencrypt/live/64.23.143.175/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/64.23.143.175/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    location / {
        proxy_pass http://tubequant-nginx:80;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 300s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
    }
}
```

No servidor, o arquivo deve ficar em:

`/opt/repositories/gameprophet/docker-data/nginx/conf.d/server-ip.conf`

(Se o diretório for de root, use um container para escrever o arquivo, como no histórico desta implementação.)

Depois:

```bash
docker exec nginx nginx -t && docker exec nginx nginx -s reload
```

### 3.6 Frontend (URL da API)

O frontend precisa usar **HTTPS na porta 443** (sem `:8002`) para a API em produção.

- **Código:** Em `apps/web/lib/api/config.ts`, o fallback de produção deve ser `https://64.23.143.175` (ou o IP/domínio do seu servidor), **sem** porta.
- **Variáveis de ambiente (ex.: Vercel):** Defina uma das duas:
  - `NEXT_PUBLIC_API_URL=https://64.23.143.175`
  - ou `NEXT_PUBLIC_SERVER_URL=https://64.23.143.175`

Importante: **não** usar `https://64.23.143.175:8002` — a porta 8002 é só HTTP; usar HTTPS nela gera o erro `SSL_ERROR_RX_RECORD_TOO_LONG`.

### 3.7 CORS na API (backend)

No servidor, no `.env` do TubeQuant (ex.: `/opt/repositories/tubequant/.env`), inclua as origens do frontend e a **chave da YouTube Data API v3** (obrigatória para resolução de handles, busca e scrapers):

```env
CORS_ORIGINS=https://tubequant.vercel.app,https://64.23.143.175
YOUTUBE_API_KEY=sua_chave_aqui
```

- **YOUTUBE_API_KEY:** crie em [Google Cloud Console](https://console.cloud.google.com/) → APIs e Serviços → Credenciais → Criar credenciais → Chave de API; habilite a **YouTube Data API v3**. Sem essa chave, a API retorna "Resolução de handle não disponível (YOUTUBE_API_KEY não configurada)".
- Ajuste o domínio do Vercel em `CORS_ORIGINS` se for outro.

Depois:

```bash
docker compose -f docker-compose.tubequant.yml restart api
```

---

## 4. Uso com domínio (opcional)

Se no futuro você tiver um domínio (ex.: `api.tubequant.com.br`) apontando para o servidor:

1. **Certificado Let's Encrypt** (porta 80 livre, nginx gameprophet parado):
   ```bash
   cd /opt/repositories/gameprophet
   docker compose stop nginx
   sudo certbot certonly --standalone -d api.tubequant.com.br \
     --config-dir /opt/repositories/gameprophet/docker-data/certs \
     --work-dir /opt/repositories/gameprophet/docker-data/certs \
     --logs-dir /opt/repositories/gameprophet/docker-data/certs \
     --email seu-email@exemplo.com --agree-tos --no-eff-email --non-interactive
   docker compose start nginx
   ```

2. **Config do Nginx:** Use o exemplo em `nginx/conf.d/api.tubequant.gameprophet.conf.example`, copie para o `conf.d` do gameprophet com o nome do domínio e paths dos certificados corretos.

3. **Frontend:** Aponte `NEXT_PUBLIC_API_URL` (ou `NEXT_PUBLIC_SERVER_URL`) para `https://api.tubequant.com.br`.

4. **CORS:** Inclua `https://api.tubequant.com.br` em `CORS_ORIGINS` no `.env` da API.

Detalhes adicionais: `docs/NGINX_SSL_SETUP.md`.

---

## 5. Referência rápida de URLs

| Uso                    | URL                              | Observação                          |
|------------------------|----------------------------------|-------------------------------------|
| API em produção (HTTPS)| `https://64.23.143.175`         | Sem porta; certificado autoassinado |
| API direta (HTTP)      | `http://64.23.143.175:8002`      | Apenas HTTP                         |
| Health check           | `https://64.23.143.175/health`   |                                     |
| Docs da API            | `https://64.23.143.175/docs`     |                                     |

---

## 6. Problemas comuns

- **SSL_ERROR_RX_RECORD_TOO_LONG ao usar `https://...:8002`**  
  A porta 8002 serve apenas HTTP. Use `https://64.23.143.175` (porta 443).

- **CORS bloqueando requisições do front**  
  Verifique `CORS_ORIGINS` no `.env` do TubeQuant no servidor e reinicie o container da API.

- **Nginx do gameprophet não resolve `tubequant-nginx`**  
  Confirme: `docker network connect tubequant_tubequant-network nginx`.

- **Certificado inválido / aviso no navegador**  
  Com certificado autoassinado para IP isso é esperado. Aceitar o aviso ou, no futuro, usar domínio + Let's Encrypt para certificado confiável.

---

## 7. Arquivos relevantes no repositório

| Caminho | Descrição |
|--------|-----------|
| `docker-compose.tubequant.yml` | Inclui serviço `nginx` (8002/8444) e API sem expor porta no host |
| `nginx/nginx.conf` | Nginx do container TubeQuant |
| `nginx/conf.d/tubequant-api.conf` | Virtual host (API) no container TubeQuant |
| `nginx/conf.d/server-ip.conf.example` | Exemplo de config no gameprophet para HTTPS no IP |
| `nginx/conf.d/api.tubequant.gameprophet.conf.example` | Exemplo para HTTPS com domínio |
| `apps/web/lib/api/config.ts` | URL base da API no frontend (fallback produção = HTTPS no IP) |
| `docs/NGINX_SSL_SETUP.md` | Detalhes de SSL com domínio e Certbot |

Este guia e os exemplos de config permitem reproduzir o deploy com Nginx e SSL (por IP ou domínio) em novos servidores ou ambientes.
