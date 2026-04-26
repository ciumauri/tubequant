# Asset Scraper (B-roll, fontes sem API)

Fase 1: processo *offline* que lê `task.json`, resolve um `.mp4` no Mixkit (HTML via httpx) e regista a URL pública em `scraped_assets`.

## Requisitos

- `DATABASE_URL` a apontar para a mesma base que a API (migração `049_scraped_assets` aplicada).
- Python com dependências de `apps/api` (incl. `httpx`).

## Execução

A partir da raiz do repositório:

```bash
export PYTHONPATH=apps/api
# opcional: copiar .env
python workers/asset_scraper/run.py workers/asset_scraper/task.example.json
```

A variável `FEATURE_SCRAPER_BROLL` **não** é necessária para o worker: o *flag* restringe apenas as rotas admin na API.

## Tarefa JSON (`v1`)

| Campo | Tipo | Obrigatório | Descrição |
|--------|------|-------------|------------|
| `schema` | `string` | sim | `asset_scrape_task` |
| `version` | `int` | sim | `1` |
| `source` | `string` | sim | ex. `mixkit` |
| `query` | `string` | sim | Palavra-chave ou categoria (será normalizada na API) |

O exit code é 0 se um URL for gravado ou já existir em cache.

## Playwright

A documentação de arquitectura previa Chromium para sites *single-page*; a *happy path* do Mixkit usa respostas HTML com links estáticos. O Playwright pode ser acrescentado numa fase posterior se o layout deixar de ser parseável com HTTP simples.
