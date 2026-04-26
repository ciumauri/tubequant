#!/usr/bin/env bash
# Define o secret CLOUDFLARE_IMAGE_WORKER_API_KEY no worker (mesmo nome da variável do .env)
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/../.."
API_ENV="$ROOT/apps/api/.env"
ROOT_ENV="$ROOT/.env"

for f in "$API_ENV" "$ROOT_ENV"; do
  if [ -f "$f" ]; then
    set -a
    source "$f" 2>/dev/null || true
    set +a
    break
  fi
done

# Não usar CLOUDFLARE_IMAGE_WORKER_API_KEY aqui: é só o Bearer da API→worker, não é token da Cloudflare.
export CLOUDFLARE_API_TOKEN="${CLOUDFLARE_API_TOKEN:-$CLOUDFLARE_API_KEY}"

if [ -z "$CLOUDFLARE_API_TOKEN" ]; then
  echo "Erro: defina CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY no .env para o Wrangler autenticar."
  exit 1
fi

if [ -z "$CLOUDFLARE_IMAGE_WORKER_API_KEY" ]; then
  echo "Erro: defina CLOUDFLARE_IMAGE_WORKER_API_KEY no .env (valor que o worker vai exigir quando a API chamar)."
  exit 1
fi

cd "$SCRIPT_DIR"
echo "$CLOUDFLARE_IMAGE_WORKER_API_KEY" | npx wrangler secret put CLOUDFLARE_IMAGE_WORKER_API_KEY
