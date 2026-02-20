#!/usr/bin/env bash
# Mostra a URL atual do Cloudflare Tunnel (lida de tunnel.log).
# Uso: ./scripts/tunnel-url.sh   ou   ssh deploy@SEU_SERVIDOR "cd /opt/repositories/tubequant && ./scripts/tunnel-url.sh"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="$(cd "$SCRIPT_DIR/.." && pwd)/tunnel.log"
if [[ ! -f "$LOG_FILE" ]]; then
  echo "Arquivo não encontrado: $LOG_FILE (túnel já foi iniciado?)" >&2
  exit 1
fi
URL=$(grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' "$LOG_FILE" 2>/dev/null | tail -1)
if [[ -z "$URL" ]]; then
  echo "URL do túnel ainda não apareceu no log. Aguarde alguns segundos e rode de novo." >&2
  exit 1
fi
echo "$URL"
