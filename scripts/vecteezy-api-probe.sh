#!/usr/bin/env bash
# Compara parâmetros da API REST Vecteezy v2 com o filtro "Only AI" do site.
#
# **Credenciais no banco (merge com .env):** use antes (recomendado)
#   cd apps/api && python scripts/vecteezy_live_probe.py
#
# Este shell só com variáveis de ambiente:
#   export VECTEEZY_ACCOUNT_ID=12345
#   export VECTEEZY_API_KEY='sua_chave'
#   ./scripts/vecteezy-api-probe.sh
#
# OpenAPI: https://api.vecteezy.com/api-docs/api/v2/swagger.json
# (no spec, ``ai_generated`` está descrito como aplicável a photos/pngs; ``duration`` a vídeos.)

set -euo pipefail

: "${VECTEEZY_ACCOUNT_ID:?defina VECTEEZY_ACCOUNT_ID}"
: "${VECTEEZY_API_KEY:?defina VECTEEZY_API_KEY}"

AID="$VECTEEZY_ACCOUNT_ID"
KEY="$VECTEEZY_API_KEY"
BASE="https://api.vecteezy.com/v2/${AID}/resources"
AUTH=( -H "Authorization: Bearer ${KEY}" )

probe() {
  local name="$1"
  local url="$2"
  echo "=== ${name} ==="
  echo "GET ${url}"
  code=$(curl -sS -o /tmp/vecteezy_api_probe.json -w "%{http_code}" "${AUTH[@]}" "$url" || true)
  echo "HTTP ${code}"
  if command -v jq >/dev/null 2>&1; then
    jq -c '{errors: .errors, count: (.resources|length? // 0), sample_ids: [.resources[0:5][]?.id?]}' /tmp/vecteezy_api_probe.json 2>/dev/null \
      || head -c 800 /tmp/vecteezy_api_probe.json
  else
    head -c 800 /tmp/vecteezy_api_probe.json
  fi
  echo ""
  echo ""
}

TERM="${VECTEEZY_PROBE_TERM:-ocean}"

probe "1) vídeo, sem filtros extra" \
  "${BASE}?term=${TERM}&content_type=video&per_page=5&page=1"

probe "2) vídeo + ai_generated=true (nome no OpenAPI)" \
  "${BASE}?term=${TERM}&content_type=video&per_page=5&page=1&ai_generated=true"

probe "3) vídeo + is_ai_generated=true (nome estilo site — pode ser ignorado pela API)" \
  "${BASE}?term=${TERM}&content_type=video&per_page=5&page=1&is_ai_generated=true"

probe "4) vídeo + duration=2_120 + ai_generated=true" \
  "${BASE}?term=${TERM}&content_type=video&per_page=5&page=1&duration=2_120&ai_generated=true"

echo "Feito. Se (2) ou (4) devolverem count=0 e (1) > 0, o parâmetro ai_generated pode estar a esvaziar vídeos na tua conta/plano."
echo "Ajuste VECTEEZY_PROBE_TERM para um termo que uses no pipeline (ex. abstract+technology)."
