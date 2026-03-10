#!/usr/bin/env bash
# Lista aplicações Cloudflare Access (para achar a que protege o worker e remover no dashboard).
# Requer CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY no .env e token com permissão Access (Account: Access: Apps and Policies - Read).
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/../.."
for f in "$ROOT/apps/api/.env" "$ROOT/.env"; do
  [ -f "$f" ] && { set -a; source "$f" 2>/dev/null || true; set +a; break; }
done
TOKEN="${CLOUDFLARE_API_TOKEN:-$CLOUDFLARE_API_KEY}"
ACCOUNT_ID="4f126eda321287c3a4d1ba48e69b3272"
if [ -z "$TOKEN" ]; then
  echo "Defina CLOUDFLARE_API_TOKEN ou CLOUDFLARE_API_KEY no .env"
  exit 1
fi
echo "Listando aplicações Access (account $ACCOUNT_ID)..."
RES=$(curl -sS -H "Authorization: Bearer $TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$ACCOUNT_ID/access/apps")
if command -v jq >/dev/null 2>&1; then
  echo "$RES" | jq -r '.result[]? | "  \(.name) | id: \(.id) | domain: \(.domain)"'
else
  echo "$RES"
fi
