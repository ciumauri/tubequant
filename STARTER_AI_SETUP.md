# Starter AI - Setup Guide

Guia completo para configurar e testar o novo módulo Starter AI no TubeQuant.

## 🚀 Setup Rápido

### 1. Rodar Migrações no Container

```bash
# Subir os containers
docker-compose up -d postgres api

# Aguardar 30s para o banco estar pronto
sleep 30

# Rodar as migrações (incluindo a nova tabela do Starter AI)
docker-compose exec api alembic upgrade head

# Verificar se as tabelas foram criadas
docker-compose exec api psql $DATABASE_URL -c "\dt" | grep -E "(niche|subniche|content_plan)"
```

### 2. Popular Dados Iniciais

```bash
# Executar script de seed
docker-compose exec api python app/scripts/seed_starter_data.py
```

### 3. Testar Endpoints

```bash
# Verificar se a API está funcionando
curl http://localhost:8001/api/starter/niches

# Testar recomendações
curl "http://localhost:8001/api/starter/recommendations?goal=income&country=BR"

# Verificar OpenAPI docs
open http://localhost:8001/docs
```

## 📋 Estrutura Criada

### Novas Tabelas
- `niches` - Nichos principais
- `subniches` - Subnichos específicos  
- `niche_scores` - Scores de oportunidade
- `subniche_scores` - Scores por subnicho
- `video_formats` - Templates de vídeo
- `content_plans` - Planos de conteúdo dos usuários
- `user_progress` - Acompanhamento de progresso

### Novos Endpoints

#### Nichos e Subnichos
```
GET /api/starter/niches                    # Listar nichos com scores
GET /api/starter/niches/{id}/subniches     # Subniches de um nicho
GET /api/starter/subniches/{id}/formats    # Formatos de vídeo
```

#### Recomendações
```
GET /api/starter/recommendations           # Recomendações personalizadas
  ?goal=income|personal|business
  &country=BR|US|...
  &time_available_hours=10
```

#### Planos de Conteúdo
```
POST /api/starter/content-plan             # Gerar plano
GET /api/starter/content-plan              # Listar planos do usuário
GET /api/starter/content-plan/{id}         # Detalhes do plano
PATCH /api/starter/content-plan/{id}/progress  # Atualizar progresso
```

## 🔧 Desenvolvimento

### Testes Unitários

```bash
# Rodar testes do Starter AI
docker-compose exec api python -m pytest app/tests/api/test_starter.py -v

# Rodar todos os testes
docker-compose exec api python -m pytest app/tests/ -v
```

### Logs e Debug

```bash
# Ver logs da API
docker-compose logs -f api

# Entrar no container para debug
docker-compose exec api bash

# Verificar tabelas no banco
docker-compose exec api psql $DATABASE_URL -c "\d niches"
```

## 📊 Exemplos de Uso

### 1. Obter Nichos Recomendados

```bash
curl -H "Authorization: Bearer SEU_TOKEN" \
  "http://localhost:8001/api/starter/niches?sort_by=score&order=desc&limit=10"
```

### 2. Gerar Plano de Conteúdo

```bash
curl -X POST \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "niche_id": 1,
    "subniche_id": 2,
    "period_days": 14,
    "goal": "income",
    "time_available_hours": 5
  }' \
  http://localhost:8001/api/starter/content-plan
```

### 3. Atualizar Progresso

```bash
curl -X PATCH \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "step": "milestone_7",
    "status": "completed"
  }' \
  http://localhost:8001/api/starter/content-plan/PLAN_ID/progress
```

## 🏗️ Arquitetura

```
apps/api/app/
├── models/niche.py              # Models SQLAlchemy
├── repositories/niche_repository.py  # Repositories
├── services/starter_service.py   # Lógica de negócio
├── schemas/starter.py           # Pydantic schemas
├── api/starter.py              # FastAPI endpoints
└── tests/api/test_starter.py   # Testes
```

## 🔄 Workflow de Deploy

1. **Development**: `docker-compose up -d postgres api`
2. **Migrations**: `docker-compose exec api alembic upgrade head`
3. **Seed Data**: `docker-compose exec api python app/scripts/seed_starter_data.py`
4. **Tests**: `docker-compose exec api python -m pytest`
5. **Production**: Atualizar `docker-compose.yml` e subir

## 🐛 Troubleshooting

### Migração não funciona
```bash
# Verificar status atual
docker-compose exec api alembic current

# Forçar migração específica
docker-compose exec api alembic upgrade 011_add_starter_ai_tables

# Recriar banco se necessário
docker-compose down -v
docker-compose up -d postgres
sleep 30
docker-compose exec api alembic upgrade head
```

### Dados não aparecem
```bash
# Verificar se seed rodou
docker-compose exec api psql $DATABASE_URL -c "SELECT COUNT(*) FROM niches;"

# Re-executar seed
docker-compose exec api python app/scripts/seed_starter_data.py
```

### Erros de permissão
```bash
# Verificar usuário no container
docker-compose exec api whoami

# Verificar permissões do banco
docker-compose exec api psql $DATABASE_URL -c "\l"
```

## 📈 Próximos Passos

1. **Worker Scoring**: Implementar cálculo automático de scores
2. **Frontend Integration**: Criar páginas React
3. **LLM Integration**: Adicionar IA para geração de conteúdo
4. **Analytics**: Métricas de uso do Starter AI
5. **A/B Testing**: Testar diferentes algoritmos de recomendação

---

## ✅ Checklist de Implementação

- [x] Models SQLAlchemy criados
- [x] Migração Alembic funcionando
- [x] Repositories implementados
- [x] Services de scoring
- [x] Endpoints FastAPI
- [x] Schemas Pydantic
- [x] Testes unitários
- [x] Script de seed
- [x] Documentação

O Starter AI está pronto para uso! 🎉
