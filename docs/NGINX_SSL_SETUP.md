# Configuração Nginx e SSL para TubeQuant (produção)

O TubeQuant segue o **mesmo padrão do photo-events**: o Nginx que escuta nas portas 80/443 é o do projeto **gameprophet** (container `nginx`). Esse Nginx faz proxy para:

- `api.registraae.com` → container `photo-events-nginx:80`
- `api.tubequant.com.br` (ou seu domínio) → container `tubequant-nginx:80`

O TubeQuant tem seu próprio container Nginx (`tubequant-nginx`) nas portas **8002** (HTTP) e **8444** (HTTPS), apenas para acesso direto por IP. O tráfego por domínio com SSL passa pelo Nginx do gameprophet.

## O que já foi feito no servidor

1. **Rede Docker**: O container `nginx` do gameprophet foi conectado à rede do TubeQuant:
   ```bash
   docker network connect tubequant_tubequant-network nginx
   ```
   Assim o Nginx do gameprophet consegue resolver `tubequant-nginx` e fazer proxy.

2. **TubeQuant com Nginx**: O `docker-compose.tubequant.yml` passou a incluir o serviço `nginx` (portas 8002 e 8444), igual ao photo-events.

## Passos para ativar HTTPS no domínio da API

Escolha um domínio para a API (ex: `api.tubequant.com.br`). O DNS deve apontar para o IP do servidor (64.23.143.175).

### 1. Criar certificados SSL (Let's Encrypt)

Os certificados ficam no mesmo lugar do gameprophet: `/opt/repositories/gameprophet/docker-data/certs`. O container `nginx` do gameprophet monta esse diretório em `/etc/letsencrypt`.

**No servidor**, com acesso ao repositório gameprophet:

```bash
cd /opt/repositories/gameprophet
export CERTS_DIR="$(pwd)/docker-data/certs"
```

Opção **A – Certbot em container (recomendado)**:

```bash
# Parar o nginx do gameprophet para liberar a porta 80 (necessário para o desafio ACME)
cd /opt/repositories/gameprophet
docker compose stop nginx

# Em seguida rodar o certbot (use o image oficial e monte o volume de certs)
docker run -it --rm \
  -v "$(pwd)/docker-data/certs:/etc/letsencrypt" \
  -v "$(pwd)/static_files:/var/www/static" \
  -p 80:80 \
  certbot/certbot certonly --standalone \
  -d api.tubequant.com.br \
  --email seu-email@exemplo.com \
  --agree-tos --no-eff-email

# Subir o nginx de novo
docker compose start nginx
```

Opção **B – Certbot instalado no host**:

Se o Certbot estiver instalado na máquina e a porta 80 estiver livre (nginx parado):

```bash
sudo certbot certonly --standalone -d api.tubequant.com.br \
  --config-dir /opt/repositories/gameprophet/docker-data/certs \
  --work-dir /opt/repositories/gameprophet/docker-data/certs \
  --logs-dir /opt/repositories/gameprophet/docker-data/certs
```

Isso cria, por exemplo:
- `docker-data/certs/live/api.tubequant.com.br/fullchain.pem`
- `docker-data/certs/live/api.tubequant.com.br/privkey.pem`

Ajuste permissões se o Nginx (container) não conseguir ler:

```bash
sudo chown -R $(whoami) /opt/repositories/gameprophet/docker-data/certs/live
```

### 2. Configurar o Nginx do gameprophet para o TubeQuant

Copie o exemplo do TubeQuant para o `conf.d` do gameprophet (no servidor):

```bash
cp /opt/repositories/tubequant/nginx/conf.d/api.tubequant.gameprophet.conf.example \
   /opt/repositories/gameprophet/docker-data/nginx/conf.d/api.tubequant.com.br.conf
```

Se usar **outro domínio**, edite o arquivo e troque `api.tubequant.com.br` pelo seu domínio (incluindo os caminhos dos certificados).

Testar e recarregar o Nginx do gameprophet:

```bash
docker exec nginx nginx -t && docker exec nginx nginx -s reload
```

### 3. Atualizar CORS no TubeQuant

No servidor, no repositório TubeQuant, configure o domínio da API no `.env`:

```bash
cd /opt/repositories/tubequant
# Edite .env e defina, por exemplo:
# CORS_ORIGINS=https://tubequant.vercel.app,https://api.tubequant.com.br
```

Reinicie a API para aplicar:

```bash
docker compose -f docker-compose.tubequant.yml restart api
```

### 4. Renovação dos certificados

O Let's Encrypt expira em ~90 dias. Para renovar:

```bash
cd /opt/repositories/gameprophet
docker compose stop nginx
docker run -it --rm \
  -v "$(pwd)/docker-data/certs:/etc/letsencrypt" \
  -v "$(pwd)/static_files:/var/www/static" \
  -p 80:80 \
  certbot/certbot renew
docker compose start nginx
```

Recomenda-se agendar um cron para `certbot renew` (e recarregar o nginx após renovação).

## Resumo da arquitetura

| Componente            | Onde roda        | Portas / Função |
|-----------------------|------------------|------------------|
| Nginx (gameprophet)   | Container `nginx`| 80, 443 – termina SSL e faz proxy para photo-events e tubequant |
| tubequant-nginx       | Container TubeQuant | 8002 (HTTP), 8444 (HTTPS) – proxy para a API |
| tubequant-api         | Container TubeQuant | 8000 (interno) – FastAPI |

- Acesso por domínio (ex: `https://api.tubequant.com.br`) → Nginx gameprophet (SSL) → `tubequant-nginx:80` → `api:8000`.
- Acesso direto por IP (ex: `http://64.23.143.175:8002`) → `tubequant-nginx:80` → `api:8000`.

## Referência: configuração do photo-events

No servidor, a config do photo-events no Nginx do gameprophet está em:

- `/opt/repositories/gameprophet/docker-data/nginx/conf.d/api.registraae.com.conf`

E os certificados em:

- `/opt/repositories/gameprophet/docker-data/certs/live/api.registraae.com/`

A configuração do TubeQuant replica esse padrão, trocando apenas o domínio e o upstream (`tubequant-nginx:80`).
