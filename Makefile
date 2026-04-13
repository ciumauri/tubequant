.PHONY: help dev dev-up dev-down dev-logs dev-build dev-fresh prod prod-up prod-down prod-logs prod-build build clean logs shell-web shell-api migrate makemigrations install-deterministic meta-ai-playwright-install meta-ai-login

# Variáveis (use `docker compose` v2; override: make DC="docker-compose" dev)
DC ?= docker compose
# Sessão Meta (Playwright): correr na máquina com ambiente gráfico; abre Chromium ligado a ESTE terminal.
META_AI_EXPORT_URL ?= https://www.meta.ai/create
# Alinhado com ``default_meta_ai_playwright_storage_path`` (apps/api/meta_ai/meta_ai_session.json).
META_AI_EXPORT_FILE ?= meta_ai/meta_ai_session.json
# META_AI_AUTO=1 → grava o JSON quando o campo de criação aparecer (sem precisar de ENTER no fim).
META_AI_AUTO ?=
# HOST_UID/HOST_GID: ficheiros criados nos bind mounts ficam com o teu utilizador (evita root no host).
COMPOSE_DEV = HOST_UID=$(shell id -u) HOST_GID=$(shell id -g) $(DC) -f docker-compose.yml -f docker-compose.dev.yml
COMPOSE_PROD = HOST_UID=$(shell id -u) HOST_GID=$(shell id -g) $(DC) -f docker-compose.tubequant.yml

# Ajuda
help:
	@echo "Comandos disponíveis:"
	@echo ""
	@echo "Desenvolvimento:"
	@echo "  make dev          - Inicia api, web, redis, video_worker e meta_ai_worker (dev)"
	@echo "  make dev-up       - Sobe os containers em modo desenvolvimento"
	@echo "  make dev-down     - Para os containers em modo desenvolvimento"
	@echo "  make dev-logs     - Mostra logs dos containers em desenvolvimento"
	@echo "  make dev-build    - Faz build das imagens em modo desenvolvimento"
	@echo "  make dev-fresh    - down + build sem cache + sobe com recriação (útil após mudar .env / deps)"
	@echo ""
	@echo "Produção:"
	@echo "  make prod         - Inicia todos os serviços em modo produção"
	@echo "  make prod-up      - Sobe os containers em modo produção"
	@echo "  make prod-down    - Para os containers em modo produção"
	@echo "  make prod-logs    - Mostra logs dos containers em produção"
	@echo "  make prod-build   - Faz build das imagens em modo produção"
	@echo ""
	@echo "Utilitários:"
	@echo "  make build        - Builda todas as imagens"
	@echo "  make clean        - Remove containers, volumes e imagens"
	@echo "  make logs         - Mostra logs de todos os serviços"
	@echo "  make shell-web - Abre shell no container do web"
	@echo "  make shell-api - Abre shell no container do api"
	@echo "  make migrate      - Executa migrações do banco de dados"
	@echo "  make makemigrations NAME='nome' - Cria nova migração"
	@echo "  make install-deterministic - Instala dependências do sistema determinístico"
	@echo "  make meta-ai-playwright-install - Instala Playwright + Chromium (apps/api), primeira vez"
	@echo "  make meta-ai-login - Abre a Meta no Chromium; ENTER grava JSON (META_AI_AUTO=1 = gravar ao ver o compositor)"

# Desenvolvimento
dev: dev-build dev-up
	@echo "✅ Serviços iniciados em modo desenvolvimento"
	@echo "Web: http://localhost:3001"
	@echo "API: http://localhost:8001"

dev-up:
	@mkdir -p generated_videos
	@$(COMPOSE_DEV) up -d --force-recreate --remove-orphans api web redis video_worker meta_ai_worker
	@echo "⏳ Aguardando serviços iniciarem..."
	@sleep 3
	@$(COMPOSE_DEV) ps

dev-down:
	@$(COMPOSE_DEV) down --remove-orphans
	@echo "✅ Serviços parados"

# Recria imagens e containers (útil quando .env ou dependências não refletem com dev-up sozinho)
dev-fresh: dev-down
	@$(COMPOSE_DEV) build --no-cache api web
	@$(COMPOSE_DEV) up -d --force-recreate --remove-orphans api web redis video_worker meta_ai_worker
	@echo "✅ Stack dev recriada (build --no-cache + up --force-recreate)"
	@$(COMPOSE_DEV) ps

dev-logs:
	$(COMPOSE_DEV) logs -f

dev-build:
	$(COMPOSE_DEV) build

# Produção
prod: prod-build prod-up
	@echo "✅ Serviços iniciados em modo produção"
	@echo "Web: http://localhost:3001"
	@echo "API: http://localhost:8001"

prod-up:
	$(COMPOSE_PROD) up -d
	@echo "⏳ Aguardando serviços iniciarem..."
	@sleep 5
	$(COMPOSE_PROD) ps

prod-down:
	$(COMPOSE_PROD) down
	@echo "✅ Serviços parados"

prod-logs:
	$(COMPOSE_PROD) logs -f

prod-build:
	$(COMPOSE_PROD) build

# Utilitários
build:
	$(COMPOSE_PROD) build --no-cache

clean:
	@echo "🧹 Limpando containers, volumes e imagens..."
	$(COMPOSE_PROD) down -v --remove-orphans
	$(COMPOSE_DEV) down -v --remove-orphans
	@docker system prune -f
	@echo "✅ Limpeza concluída"

logs:
	$(COMPOSE_PROD) logs -f

shell-web:
	$(COMPOSE_PROD) exec web sh

shell-api:
	$(COMPOSE_PROD) exec api sh

migrate:
	$(COMPOSE_PROD) exec api alembic upgrade head

makemigrations:
	@if [ -z "$(NAME)" ]; then \
		echo "❌ Use: make makemigrations NAME='nome da migração'"; \
		exit 1; \
	fi
	$(COMPOSE_PROD) exec api alembic revision --autogenerate -m "$(NAME)"
	@echo "✅ Migração criada: $(NAME)"

# Instalação do Sistema Determinístico
# ATENÇÃO: este target deve ser chamado APENAS dentro de um container Docker (ex: via Dockerfile).
# NÃO execute na máquina host. Use: make dev  (que usa docker-compose build)
install-deterministic:
	@if [ ! -f /.dockerenv ]; then \
		echo "❌ ERRO: install-deterministic só deve rodar dentro de um container Docker."; \
		echo "   Use 'make dev' para subir o ambiente com Docker Compose."; \
		exit 1; \
	fi
	@echo "🚀 Instalando dependências do Sistema Determinístico Tubequant V3..."
	@echo "📦 Instalando pacotes do sistema..."
	@apt-get update && apt-get install -y \
		ffmpeg \
		libavformat-dev \
		libavcodec-dev \
		libavdevice-dev \
		libavutil-dev \
		libswscale-dev \
		libswresample-dev \
		python3-dev \
		build-essential \
		&& rm -rf /var/lib/apt/lists/* || true
	@echo "🐍 Instalando dependências Python..."
	@pip install --upgrade pip setuptools wheel
	@pip install --no-cache-dir --retries 10 --prefer-binary \
		youtube-transcript-api \
		yt-dlp \
		openai-whisper \
		ffmpeg-python \
		sqlalchemy \
		alembic \
		fastapi \
		uvicorn \
		python-dotenv \
		pydantic \
		requests \
		structlog
	@echo "🧠 Baixando modelo Whisper base..."
	@python -c "import whisper; whisper.load_model('base')" || echo "⚠️  Whisper será baixado no primeiro uso"
	@echo "📚 Baixando NLTK data..."
	@python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)" || true
	@echo "✅ Sistema Determinístico Tubequant V3 instalado com sucesso!"

# Meta AI: export de storage_state (login na janela do Playwright; ENTER no terminal grava o JSON)
meta-ai-playwright-install:
	@echo "Instalando Playwright em apps/api..."
	cd apps/api && pip install playwright && playwright install chromium
	@echo "Pronto. Na raiz do repo: make meta-ai-login"

meta-ai-login:
	@echo ""
	@echo ">>> Abre o Chromium na Meta nesta máquina. Faça login até ver a página de criar."
	@echo "    Sem META_AI_AUTO: volte ao terminal e prima ENTER para gravar."
	@echo "    Com META_AI_AUTO=1: o JSON grava quando o campo de criação aparecer (até 10 min)."
	@echo ""
	cd apps/api && python3 scripts/export_meta_ai_playwright_session.py \
		$(if $(strip $(META_AI_AUTO)),--auto )--url "$(META_AI_EXPORT_URL)" "$(META_AI_EXPORT_FILE)"

# Padrão
.DEFAULT_GOAL := help
