# 🚀 Configuração CI/CD - Deploy TubeQuant no servidor

**Frontend (Next.js)** é deployado no **Vercel**. O servidor roda apenas **API**, **workers** e **jobs** (Postgres, API, workers, snapshots-job). Este guia cobre o deploy no servidor via GitHub Actions.

## ⚠️ Servidor com outros sistemas (ex.: photo-events-platform)

O deploy segue o mesmo padrão do **photo-events-platform**: cada projeto tem seu próprio compose e diretório, e **só** os containers desse projeto são afetados.

- **Compose exclusivo:** sempre use `docker compose -f docker-compose.tubequant.yml` (nunca `docker compose` sem `-f`). Assim apenas os serviços do TubeQuant são criados/parados; photo-events e outros stacks **não** são tocados.
- **Porta da API:** neste servidor o photo-events usa **8001** (nginx). O TubeQuant usa **8002** por padrão. Se precisar de outra porta, defina `API_PORT` no `.env`.
- **Postgres:** não expõe porta no host (só na rede interna `tubequant-network`), igual ao photo-events (db só interno).
- **Nomes:** containers (`tubequant-*`), rede (`tubequant-network`) e volumes (`tubequant_postgres_data`) são prefixados, como `photo-events-*` no outro projeto.

## 📋 Pré-requisitos

1. Repositório no GitHub: `https://github.com/ciumauri/tubequant`
2. Servidor com Docker e Docker Compose instalados
3. Chave SSH configurada no servidor

## 🔑 Configurar Secrets no GitHub

1. Vá em **Settings > Secrets and variables > Actions** no repositório **tubequant**
2. Clique em **New repository secret**
3. Adicione os seguintes secrets:

### `SSH_PRIVATE_KEY`
Chave privada SSH para acesso ao servidor.

**Como gerar (se não tiver):**
```bash
ssh-keygen -t ed25519 -C "deploy@tubequant" -f ~/.ssh/tubequant-deploy
```

**Copiar chave privada (para colar no GitHub):**
```bash
cat ~/.ssh/tubequant-deploy
```

**Adicionar chave pública no servidor:**
```bash
# No servidor
mkdir -p ~/.ssh
echo "SUA_CHAVE_PUBLICA_AQUI" >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

### `SERVER_USER`
Usuário SSH do servidor (ex: `deploy` — o mesmo do photo-events e outros projetos no servidor).

### `SERVER_HOST`
IP ou domínio do servidor (ex: `64.23.143.175`).

**Neste servidor** (com photo-events e outros): use **`deploy`** em `SERVER_USER` e o mesmo host dos outros projetos. A chave `deploy@photo-events` está em `~/.ssh/authorized_keys` do usuário **deploy**.

## ✅ Como funciona o deploy automático

1. **Push para `main` ou `master`** → dispara o workflow
2. **GitHub Actions** faz checkout, configura SSH e envia o código via **rsync** para `/opt/repositories/tubequant`
3. No servidor: **docker compose -f docker-compose.tubequant.yml up -d --build**
4. **Health check** na API (`http://SERVER_HOST:8002/health`)

## 🎯 Executar deploy manualmente (Actions)

1. No GitHub: **Actions** > **Deploy TubeQuant**
2. **Run workflow** > escolha a branch > **Run workflow**

## 📝 Primeira execução no servidor

1. **Criar o arquivo `.env` no servidor:**
   ```bash
   ssh SEU_USUARIO@SEU_SERVIDOR
   mkdir -p /opt/repositories/tubequant
   cd /opt/repositories/tubequant
   nano .env
   ```

   Exemplo mínimo de `.env`:
   ```env
   POSTGRES_USER=tubequant_user
   POSTGRES_PASSWORD=senha_forte_aqui
   POSTGRES_DB=tubequant
   SECRET_KEY=outra_chave_secreta_forte
   DEBUG=false
   API_PORT=8002
   CORS_ORIGINS=https://tubequant.vercel.app
   JOBS_TOKEN=opcional_para_job_de_snapshots
   ```
   No front (Vercel), defina `NEXT_PUBLIC_SERVER_URL` com a URL pública da API (ex: `http://SEU_SERVIDOR:8001` ou domínio com proxy).

2. **Subir os containers (primeira vez ou após configurar .env):**
   ```bash
   cd /opt/repositories/tubequant
   docker compose -f docker-compose.tubequant.yml up -d --build
   ```

   Ou use o script local (após configurar `SERVER_USER` e `SERVER_HOST`):
   ```bash
   export SERVER_USER=deploy
   export SERVER_HOST=64.23.143.175
   ./deploy-to-production.sh
   ```

## 🗃️ Migrations (sempre no container)

**Não rode `alembic` localmente no host.** Rode sempre **dentro do container** da API.

- **Na subida do container:** o comando do serviço `api` já executa `alembic upgrade head` antes do uvicorn.
- **Para rodar migrations manualmente no container:**
  ```bash
  # Local (docker-compose.yml)
  docker compose exec api alembic upgrade head

  # Servidor (docker-compose.tubequant.yml)
  docker compose -f docker-compose.tubequant.yml exec api alembic upgrade head
  ```

## 📦 Subir um novo container / atualizar

- **Pelo CI/CD:** faça push para `main` ou `master`; o workflow envia o código e roda `docker compose ... up -d --build`.
- **Manual no servidor:**
  ```bash
  ssh SEU_USUARIO@SEU_SERVIDOR
  cd /opt/repositories/tubequant
  git pull   # se tiver clonado por git
  docker compose -f docker-compose.tubequant.yml up -d --build
  ```

## 🔍 Verificar logs

### No GitHub Actions
- **Actions** > clique no workflow > abra o job e veja os logs.

### No servidor
```bash
ssh SEU_USUARIO@SEU_SERVIDOR
cd /opt/repositories/tubequant
docker compose -f docker-compose.tubequant.yml logs -f
```

## 🐛 Troubleshooting

### "Permission denied (publickey)"
- Confirme o secret `SSH_PRIVATE_KEY` (chave privada completa).
- No servidor: `~/.ssh/authorized_keys` deve conter a chave pública correspondente.

### "Connection refused"
- Teste: `ping SEU_SERVIDOR` e verifique firewall (portas 22 e 8002 para a API do TubeQuant).

### Container não inicia
- Logs: `docker compose -f docker-compose.tubequant.yml logs api` (ou `postgres`, `workers`).
- Confirme `.env` (senhas, `DATABASE_URL` implícita pelas variáveis de postgres).

### Health check falha no workflow
- Containers podem levar mais de 20s para ficar saudáveis; o workflow continua mesmo se o health check falhar.
- No servidor: `curl http://localhost:8002/health`.

## 🔄 Resumo: atualizar código e subir novo container

```bash
git add .
git commit -m "Sua mensagem"
git push origin main
```

O deploy roda automaticamente. Para deploy apenas manual no servidor, use o script ou os comandos da seção “Subir um novo container / atualizar” acima.
