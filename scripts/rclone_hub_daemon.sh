#!/bin/bash
set -euo pipefail

# Optional foreground polling daemon wrapping scripts/rclone_hub_sync.sh.
# Stops cleanly on Ctrl-C (SIGINT/SIGTERM) or when compute_hub/STOP exists.
#
# Usage:
#   INTERVAL_SEC=15 RCLONE_REMOTE=gdrive:ai-compute-hub LOCAL_HUB_DIR=./compute_hub bash scripts/rclone_hub_daemon.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOCAL_DIR="${LOCAL_HUB_DIR:-./compute_hub}"
INTERVAL="${INTERVAL_SEC:-15}"

STOPPING=0
trap 'STOPPING=1; echo "Stopping rclone hub daemon..."' INT TERM

echo "Starting rclone hub sync daemon (interval=${INTERVAL}s, dir=${LOCAL_DIR}). Ctrl-C or create ${LOCAL_DIR}/STOP to exit."
while [ "$STOPPING" -eq 0 ]; do
    if [ -f "$LOCAL_DIR/STOP" ]; then
        echo "STOP sentinel detected at $LOCAL_DIR/STOP; exiting daemon."
        break
    fi
    LOCAL_HUB_DIR="$LOCAL_DIR" bash "$SCRIPT_DIR/rclone_hub_sync.sh" || true
    sleep "$INTERVAL"
done
