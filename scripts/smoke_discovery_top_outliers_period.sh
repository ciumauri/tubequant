#!/usr/bin/env bash
# Smoke HTTP real: GET /api/discovery/top-outliers com filtro days_ago (published_at).
# Falha se o índice tiver vídeos mas período 180d devolver 0 com todos published_at NULL.
#
# Uso: ./scripts/smoke_discovery_top_outliers_period.sh
# Opcional: API_BASE_URL=http://127.0.0.1:8001 ACCESS_TOKEN=eyJ...

set -euo pipefail
API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8001}"
API_BASE_URL="${API_BASE_URL%/}"

if [[ -n "${ACCESS_TOKEN:-}" ]]; then
  TOKEN="$ACCESS_TOKEN"
else
  EMAIL="smoke_period_$(date +%s)@example.com"
  PASS="smoke123456"
  REG=$(curl -sS -w "\n%{http_code}" -X POST "${API_BASE_URL}/api/auth/register" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${EMAIL}\",\"password\":\"${PASS}\"}")
  RC=$(echo "$REG" | tail -1)
  if [[ "$RC" != "201" ]]; then
    echo "register falhou HTTP=$RC" >&2
    exit 1
  fi
  L=$(curl -sS -X POST "${API_BASE_URL}/api/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${EMAIL}\",\"password\":\"${PASS}\"}")
  TOKEN=$(echo "$L" | python3 -c "import sys,json; print(json.load(sys.stdin).get('access_token') or '')")
  if [[ -z "$TOKEN" ]]; then
    echo "login sem access_token" >&2
    exit 1
  fi
fi

fetch() {
  local qs="$1"
  curl -sS -w "\n%{http_code}" "${API_BASE_URL}/api/discovery/top-outliers?${qs}" \
    -H "Authorization: Bearer ${TOKEN}"
}

ALL_RAW=$(fetch "min_z_score=0&limit=3")
ALL_HC=$(echo "$ALL_RAW" | tail -1)
ALL_BODY=$(echo "$ALL_RAW" | sed '$d')
if [[ "$ALL_HC" != "200" ]]; then
  echo "SMOKE: all_time HTTP $ALL_HC body=$ALL_BODY" >&2
  exit 1
fi

PER_RAW=$(fetch "min_z_score=0&days_ago=180&limit=10")
PER_HC=$(echo "$PER_RAW" | tail -1)
PER_BODY=$(echo "$PER_RAW" | sed '$d')
if [[ "$PER_HC" != "200" ]]; then
  echo "SMOKE: days_ago=180 HTTP $PER_HC body=$PER_BODY" >&2
  exit 1
fi

ALL_TMP=$(mktemp)
PER_TMP=$(mktemp)
trap 'rm -f "$ALL_TMP" "$PER_TMP"' EXIT
printf '%s' "$ALL_BODY" >"$ALL_TMP"
printf '%s' "$PER_BODY" >"$PER_TMP"
python3 -c "
import json

with open('$ALL_TMP') as f:
    all_d = json.load(f)
with open('$PER_TMP') as f:
    per_d = json.load(f)
all_n = len(all_d.get('items') or [])
per_n = len(per_d.get('items') or [])
missing = per_d.get('meta', {}).get('published_at_missing_in_index')
print('OK all_time items=', all_n, '| days_ago=180 items=', per_n, '| missing_published_at=', missing)

if all_n > 0 and per_n == 0 and missing and int(missing) > 0:
    raise SystemExit(
        f'FALHA: índice tem vídeos mas filtro 180d vazio — {missing} sem published_at. '
        'Corra backfill (só scraper): admin discovery → Backfill datas publicação, ou '
        'docker exec tubequant-api python -c \"from app.core.database import SessionLocal; '
        'from app.services.discovery_cache_published_backfill import run_published_backfill_batches; '
        'db=SessionLocal(); print(run_published_backfill_batches(db)); db.close()\"'
    )

if per_n > 0:
    for it in per_d['items'][:3]:
        if not it.get('published_at'):
            raise SystemExit('FALHA: item no filtro 180d sem published_at na resposta')
    print('SMOKE período: filtro 180d retornou dados com published_at')
elif all_n == 0:
    print('SMOKE: índice vazio — ignorar filtro período')
else:
    print('SMOKE: período vazio mas sem missing_pub — aceitável (nenhum vídeo na janela)')
"
