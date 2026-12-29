#!/bin/bash
set -euo pipefail

# Headless VPS <-> Google Drive mailbox sync for the zero-tunnel Colab Compute Hub.
# IMPORTANT: Explicitly excludes models/** so large GPU weights never fill VPS disk.
#
# Usage:
#   RCLONE_REMOTE=gdrive:ai-compute-hub LOCAL_HUB_DIR=./compute_hub bash scripts/rclone_hub_sync.sh

REMOTE="${RCLONE_REMOTE:-gdrive:ai-compute-hub}"
LOCAL_DIR="${LOCAL_HUB_DIR:-./compute_hub}"

if ! command -v rclone >/dev/null 2>&1; then
    echo "Error: rclone is not installed. See https://rclone.org/install/" >&2
    exit 1
fi

mkdir -p "$LOCAL_DIR/jobs/pending" "$LOCAL_DIR/jobs/running" "$LOCAL_DIR/jobs/done" "$LOCAL_DIR/jobs/failed" "$LOCAL_DIR/inputs" "$LOCAL_DIR/outputs"

# Push newly queued local job manifests, staged asset inputs (non-secret!), and STOP sentinel if present
rclone copy "$LOCAL_DIR/inputs" "$REMOTE/inputs" --fast-list --create-empty-src-dirs || true
rclone copy "$LOCAL_DIR/jobs/pending" "$REMOTE/jobs/pending" --fast-list --create-empty-src-dirs
if [ -f "$LOCAL_DIR/STOP" ]; then
    rclone copy "$LOCAL_DIR/STOP" "$REMOTE/" --ignore-errors || true
fi

# Pull completed/failed markers, outputs, and heartbeat back to the VPS (never pull models/)
rclone copy "$REMOTE/heartbeat.json" "$LOCAL_DIR/" --ignore-errors || true
rclone copy "$REMOTE/jobs/running" "$LOCAL_DIR/jobs/running" --fast-list || true
rclone copy "$REMOTE/jobs/done" "$LOCAL_DIR/jobs/done" --fast-list || true
rclone copy "$REMOTE/jobs/failed" "$LOCAL_DIR/jobs/failed" --fast-list || true
rclone copy "$REMOTE/outputs" "$LOCAL_DIR/outputs" --fast-list --exclude "models/**"

echo "Synced Colab Compute Hub ($LOCAL_DIR <-> $REMOTE)"
