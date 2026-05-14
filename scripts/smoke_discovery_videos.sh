#!/usr/bin/env bash
# Smoke HTTP real: regista utilizador descartável, faz login, chama GET /api/discovery/videos.
# Uso: ./scripts/smoke_discovery_videos.sh
# Opcional: API_BASE_URL=http://127.0.0.1:8001 ACCESS_TOKEN=eyJ... (pula registo/login)
#
# Sem chave Data API: a API usa raspagem (como o Explorador de Vídeo) e deve responder HTTP 200.

set -euo pipefail
API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8001}"
API_BASE_URL="${API_BASE_URL%/}"

if [[ -n "${ACCESS_TOKEN:-}" ]]; then
  TOKEN="$ACCESS_TOKEN"
else
  EMAIL="smoke_$(date +%s)@example.com"
  PASS="smoke123456"
  REG=$(curl -sS -w "\n%{http_code}" -X POST "${API_BASE_URL}/api/auth/register" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${EMAIL}\",\"password\":\"${PASS}\"}")
  RC=$(echo "$REG" | tail -1)
  RB=$(echo "$REG" | sed '$d')
  if [[ "$RC" != "201" ]]; then
    echo "register falhou HTTP=$RC body=$RB" >&2
    exit 1
  fi
  L=$(curl -sS -X POST "${API_BASE_URL}/api/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${EMAIL}\",\"password\":\"${PASS}\"}")
  TOKEN=$(echo "$L" | python3 -c "import sys,json; print(json.load(sys.stdin).get('access_token') or '')")
  if [[ -z "$TOKEN" ]]; then
    echo "login sem access_token: $L" >&2
    exit 1
  fi
fi

QS="sort_by=multiplier&sort_order=desc&region_code=BR&outliers_only=true&from=0&size=5&exclude_music=true"
RAW=$(curl -sS -w "\n%{http_code}" "${API_BASE_URL}/api/discovery/videos?${QS}" \
  -H "Authorization: Bearer ${TOKEN}")
HC=$(echo "$RAW" | tail -1)
BODY=$(echo "$RAW" | sed '$d')

if [[ "$HC" != "200" ]]; then
  echo "SMOKE: HTTP $HC body=$BODY" >&2
  exit 1
fi

echo "$BODY" | python3 -c "
import json, sys
d = json.load(sys.stdin)
assert 'hits' in d and isinstance(d['hits'], list), 'falta hits[]'
assert 'pagination' in d, 'falta pagination'
assert 'meta' in d, 'falta meta'
m = d['meta']
x = m.get('outlier_min_multiplier_applied')
assert isinstance(x, (int, float)), f'outlier_min_multiplier_applied deve ser número, veio {type(x).__name__}: {x!r}'
assert m.get('exclude_music') in (True, False)
print('OK HTTP 200 | hits=', len(d['hits']), 'total=', d['pagination'].get('total'), '| multiplier_meta=', x, '| key_source=', m.get('youtube_key_source'))
"
