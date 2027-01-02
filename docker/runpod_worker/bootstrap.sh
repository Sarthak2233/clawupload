#!/usr/bin/env bash
set -euo pipefail

# Ephemeral RunPod bootstrap: always attempts self-termination on exit so credits never bleed.
cleanup() {
  if [[ -n "${RUNPOD_API_KEY:-}" && -n "${RUNPOD_POD_ID:-}" ]]; then
    echo "[bootstrap] Self-terminating pod ${RUNPOD_POD_ID} via RunPod REST v2..."
    curl -sS -X DELETE \
      -H "Authorization: Bearer ${RUNPOD_API_KEY}" \
      "https://api.runpod.io/v2/pods/${RUNPOD_POD_ID}" >/dev/null || true
  fi
}
trap cleanup EXIT

export HF_HUB_ENABLE_HF_TRANSFER=1
if [[ "${RUNPOD_STORAGE_MODE:-ephemeral}" == "network_volume" && -d "/runpod-volume" ]]; then
  export MODELS_DIR="/runpod-volume/models"
else
  export MODELS_DIR="/tmp/models"
fi
mkdir -p "${MODELS_DIR}"

echo "[bootstrap] Using MODELS_DIR=${MODELS_DIR} (storage_mode=${RUNPOD_STORAGE_MODE:-ephemeral})"
python3 /workspace/runpod_worker.py
