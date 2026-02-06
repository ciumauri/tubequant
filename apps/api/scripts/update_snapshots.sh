#!/bin/bash
# Script para atualizar snapshots de canais via endpoint de jobs
# Uso: ./update_snapshots.sh

set -e

# Carrega variáveis do .env se existir
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Configurações padrão
API_URL="${API_URL:-http://localhost:8001}"
JOBS_TOKEN="${JOBS_TOKEN:-}"

if [ -z "$JOBS_TOKEN" ]; then
    echo "Erro: JOBS_TOKEN não configurado. Configure no .env ou exporte a variável."
    exit 1
fi

echo "Atualizando snapshots de canais..."
echo "API: $API_URL"
echo ""

response=$(curl -s -w "\n%{http_code}" -X POST \
    -H "X-Jobs-Token: $JOBS_TOKEN" \
    -H "Content-Type: application/json" \
    "$API_URL/api/channels/jobs/update-snapshots")

http_code=$(echo "$response" | tail -n1)
body=$(echo "$response" | sed '$d')

if [ "$http_code" -eq 200 ]; then
    echo "✅ Sucesso!"
    echo "$body" | python3 -m json.tool 2>/dev/null || echo "$body"
else
    echo "❌ Erro (HTTP $http_code):"
    echo "$body"
    exit 1
fi
