.PHONY: help dev dev-up dev-down dev-logs dev-build prod prod-up prod-down prod-logs prod-build build clean logs shell-frontend shell-backend migrate makemigrations

# Variáveis
COMPOSE_DEV = docker-compose -f docker-compose.yml -f docker-compose.dev.yml
COMPOSE_PROD = docker-compose -f docker-compose.yml

# Ajuda
help:
	@echo "Comandos disponíveis:"
	@echo ""
	@echo "Desenvolvimento:"
	@echo "  make dev          - Inicia todos os serviços em modo desenvolvimento"
	@echo "  make dev-up       - Sobe os containers em modo desenvolvimento"
	@echo "  make dev-down     - Para os containers em modo desenvolvimento"
	@echo "  make dev-logs     - Mostra logs dos containers em desenvolvimento"
	@echo "  make dev-build    - Faz build das imagens em modo desenvolvimento"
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
	@echo "  make shell-frontend - Abre shell no container do frontend"
	@echo "  make shell-backend  - Abre shell no container do backend"
	@echo "  make migrate      - Executa migrações do banco de dados"
	@echo "  make makemigrations NAME='nome' - Cria nova migração"

# Desenvolvimento
dev: dev-build dev-up
	@echo "✅ Serviços iniciados em modo desenvolvimento"
	@echo "Frontend: http://localhost:3001"
	@echo "Backend: http://localhost:8001"

dev-up:
	$(COMPOSE_DEV) up -d
	@echo "⏳ Aguardando serviços iniciarem..."
	@sleep 3
	@$(COMPOSE_DEV) ps

dev-down:
	$(COMPOSE_DEV) down
	@echo "✅ Serviços parados"

dev-logs:
	$(COMPOSE_DEV) logs -f

dev-build:
	$(COMPOSE_DEV) build

# Produção
prod: prod-build prod-up
	@echo "✅ Serviços iniciados em modo produção"
	@echo "Frontend: http://localhost:3001"
	@echo "Backend: http://localhost:8001"

prod-up:
	$(COMPOSE_PROD) up -d
	@echo "⏳ Aguardando serviços iniciarem..."
	@sleep 5
	@$(COMPOSE_PROD) ps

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

shell-frontend:
	$(COMPOSE_PROD) exec frontend sh

shell-backend:
	$(COMPOSE_PROD) exec backend sh

migrate:
	$(COMPOSE_PROD) exec backend alembic upgrade head

makemigrations:
	@if [ -z "$(NAME)" ]; then \
		echo "❌ Use: make makemigrations NAME='nome da migração'"; \
		exit 1; \
	fi
	$(COMPOSE_PROD) exec backend alembic revision --autogenerate -m "$(NAME)"
	@echo "✅ Migração criada: $(NAME)"

# Padrão
.DEFAULT_GOAL := help
