# Comando das migrations (Alembic)

As migrations rodam **dentro do container** da API na subida (docker-compose). Para rodar manualmente:

## No container (recomendado)

```bash
docker compose exec api alembic upgrade head
```

Com o compose de produção:

```bash
docker compose -f docker-compose.tubequant.yml exec api alembic upgrade head
```

## Fora do container (com DATABASE_URL no ambiente)

```bash
cd apps/api && alembic upgrade head
```

## Ver revisão atual

```bash
docker compose exec api alembic current
```

## Criar nova migration

```bash
cd apps/api && alembic revision -m "descricao_da_mudanca"
```

Edite o arquivo em `apps/api/alembic/versions/` e depois rode `alembic upgrade head`.

## Migrations relevantes

- **035_sidebar_module_visibility** — Cria a tabela `sidebar_module_visibility` (page_id, visibility) usada pela tela Admin → Módulos do menu. Ver `docs/ADMIN_SIDEBAR_MODULES.md`.
