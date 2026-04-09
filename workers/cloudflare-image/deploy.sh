#!/usr/bin/env bash
# Deploy do worker: CLOUDFLARE_API_TOKEN (ou CLOUDFLARE_API_KEY) no .env.
# CLOUDFLARE_ACCOUNT_ID opcional: sobrescreve account_id do wrangler.toml (mesma conta que o token).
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

# Token Cloudflare (deploy): NÃO usar CLOUDFLARE_IMAGE_WORKER_API_KEY — é só o Bearer API→worker.
export CLOUDFLARE_API_TOKEN="${CLOUDFLARE_API_TOKEN:-$CLOUDFLARE_API_KEY}"

if [ -z "$CLOUDFLARE_API_TOKEN" ]; then
  echo "Erro: defina CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY no .env (apps/api/.env ou raiz)."
  exit 1
fi

# Opcional: força conta (tem de coincidir com a conta do token)
if [ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ]; then
  export CLOUDFLARE_ACCOUNT_ID
fi

cd "$SCRIPT_DIR"
npx wrangler deploy
