#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"

echo "[scene_animator] Setup SVD"
echo "  dir: ${SCRIPT_DIR}"

if [[ ! -d "${VENV_DIR}" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
source "${VENV_DIR}/bin/activate"

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "[scene_animator] GPU detectada -> torch CUDA"
  pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
else
  echo "[scene_animator] Sem GPU -> torch CPU"
  pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
fi

pip install -r "${SCRIPT_DIR}/requirements.txt"

echo "[scene_animator] Setup concluído."
echo "Para baixar modelo:"
echo "  source ${VENV_DIR}/bin/activate"
echo "  python ${SCRIPT_DIR}/download_models.py"
