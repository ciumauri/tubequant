#!/usr/bin/env bash
# Deploy do worker: usa CLOUDFLARE_IMAGE_WORKER_API_KEY ou CLOUDFLARE_API_TOKEN do .env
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

# Token para o Wrangler (deploy): CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY
export CLOUDFLARE_API_TOKEN="${CLOUDFLARE_API_TOKEN:-${CLOUDFLARE_API_KEY:-$CLOUDFLARE_IMAGE_WORKER_API_KEY}}"

if [ -z "$CLOUDFLARE_API_TOKEN" ]; then
  echo "Erro: defina CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY no .env (apps/api/.env ou raiz)."
  exit 1
fi

cd "$SCRIPT_DIR"
npx wrangler deploy
