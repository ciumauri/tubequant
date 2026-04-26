#!/usr/bin/env bash
# Exemplo: build e push para o registry (ajusta IMAGE).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
IMAGE="${IMAGE:-ghcr.io/SEU_USUARIO/tubequant-runpod-video:latest}"

docker build -f "${ROOT}/workers/runpod-video-renderer/Dockerfile" -t "${IMAGE}" "${ROOT}"
echo "Build OK: ${IMAGE}"
echo "Próximo passo: docker push ${IMAGE}"
echo "No RunPod: New Template → Docker image → ${IMAGE} → HTTP port 8000 → Save → copie o Template ID para RUNPOD_POD_TEMPLATE_ID"
