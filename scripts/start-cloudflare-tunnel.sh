#!/usr/bin/env bash
#
# Inicia um Cloudflare Tunnel (cloudflared) para a porta 8002 da API TubeQuant.
# Gera uma URL HTTPS válida (ex: https://xxx.trycloudflare.com) para o front conectar
# sem erro de certificado/Mixed Content.
#
# Uso: ./scripts/start-cloudflare-tunnel.sh [porta]
#       Porta padrão: 8002. O log da URL fica em tunnel.log (no diretório atual).
#

set -e

PORT="${1:-8002}"
LOG_FILE="tunnel.log"
PID_FILE="tunnel.pid"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

install_cloudflared() {
  if command -v cloudflared &>/dev/null; then
    return 0
  fi
  echo "cloudflared não encontrado. Instalando..."
  ARCH=$(uname -m)
  case "$ARCH" in
    x86_64)  ARCH="amd64" ;;
    aarch64|arm64) ARCH="arm64" ;;
    *) echo "Arquitetura não suportada: $ARCH"; exit 1 ;;
  esac
  LATEST=$(curl -sL https://api.github.com/repos/cloudflare/cloudflared/releases/latest | grep "tag_name" | sed -E 's/.*"([^"]+)".*/\1/')
  URL="https://github.com/cloudflare/cloudflared/releases/download/${LATEST}/cloudflared-linux-${ARCH}"
  TMP="/tmp/cloudflared-$$"
  curl -sL -o "$TMP" "$URL"
  chmod +x "$TMP"
  sudo mv "$TMP" /usr/local/bin/cloudflared
  echo "cloudflared instalado em /usr/local/bin/cloudflared"
}

if ! command -v cloudflared &>/dev/null; then
  install_cloudflared
fi

if [[ -f "$PID_FILE" ]]; then
  OLD_PID=$(cat "$PID_FILE")
  if kill -0 "$OLD_PID" 2>/dev/null; then
    echo "Túnel já em execução (PID $OLD_PID). Para reiniciar: kill $OLD_PID e rode este script de novo."
    echo "URL atual pode estar em $LOG_FILE"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

echo "Iniciando Cloudflare Tunnel para http://127.0.0.1:${PORT} ..."
echo "Log e URL em: $REPO_ROOT/$LOG_FILE"
{
  echo "=== $(date -Iseconds) ==="
  cloudflared tunnel --url "http://127.0.0.1:${PORT}"
} >> "$LOG_FILE" 2>&1 &
TUNNEL_PID=$!
echo "$TUNNEL_PID" > "$PID_FILE"

sleep 5
if ! kill -0 "$TUNNEL_PID" 2>/dev/null; then
  echo "Erro: processo do túnel encerrou. Veja $LOG_FILE"
  rm -f "$PID_FILE"
  exit 1
fi

echo "Túnel em background (PID $TUNNEL_PID)."
echo "Aguardando URL no log..."
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if grep -q "trycloudflare.com" "$LOG_FILE" 2>/dev/null; then
    URL=$(grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' "$LOG_FILE" | tail -1)
    if [[ -n "$URL" ]]; then
      echo ""
      echo ">>> URL HTTPS do túnel: $URL"
      echo ">>> Defina no front (Vercel): NEXT_PUBLIC_API_URL=$URL"
      echo ">>> Adicione ao CORS da API (CORS_ORIGINS) se necessário; *.trycloudflare.com já é aceito por padrão."
      break
    fi
  fi
  sleep 2
done

echo ""
echo "Para ver o log em tempo real: tail -f $LOG_FILE"
echo "Para encerrar o túnel: kill $TUNNEL_PID"
