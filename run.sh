#!/bin/bash
set -euo pipefail

echo "═══════════════════════════════════════════════════════════════"
echo "ClawUpload - Automated YouTube Video Generator"
echo "═══════════════════════════════════════════════════════════════"

# ─────────────────────────────────────────────────────────────────────
# .env validation
# ─────────────────────────────────────────────────────────────────────

if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        echo ".env file not found. Creating from .env.example ..."
        cp .env.example .env
        echo "Please edit .env with your API keys, then run again."
        exit 1
    fi
    echo "Missing .env file. Copy .env.example to .env and configure your keys."
    exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

# ─────────────────────────────────────────────────────────────────────
# Required keys check
# ─────────────────────────────────────────────────────────────────────

if [ -z "${OPENROUTER_API_KEY:-}" ] || [ "$OPENROUTER_API_KEY" = "your_openrouter_api_key_here" ]; then
    echo "ERROR: OPENROUTER_API_KEY not set in .env"
    echo "Get your key from: https://openrouter.ai/keys"
    exit 1
fi

if [ -z "${YOUTUBE_ACCESS_TOKEN_JSON:-}" ] && [ -z "${YOUTUBE_ACCESS_TOKEN:-}" ] && [ -z "${YOUTUBE_TOKEN_FILE:-}" ] && [ ! -f youtube_token.json ] && [ ! -f client_secrets.json ]; then
    echo "WARNING: No YouTube OAuth credentials found."
    echo "Video will be saved locally but upload will fail."
    echo "Set YOUTUBE_ACCESS_TOKEN_JSON in .env (see .env.example)."
    echo ""
fi

# ─────────────────────────────────────────────────────────────────────
# Display configuration
# ─────────────────────────────────────────────────────────────────────

PIPELINE="${CLAWUPLOAD_PIPELINE:-shorts}"
DOMAIN="${CLAWUPLOAD_DOMAIN:-}"
NICHE="${CLAWUPLOAD_NICHE:-philosophy}"
TOPIC="${CLAWUPLOAD_TOPIC:-}"
TTS_URL="${XTTS_SERVICE_URL:-http://xtts-service:8020}"
USE_TTS="${1:-}"

echo ""
echo "Configuration:"
echo "  Pipeline:     ${PIPELINE}"
if [ "$PIPELINE" = "shorts" ]; then
    echo "  Domain:       ${DOMAIN:-all}"
else
    echo "  Niche:        ${NICHE}"
    if [ -n "$TOPIC" ]; then
        echo "  Topic:        ${TOPIC}"
    fi
fi
echo "  TTS Service:  ${TTS_URL}"
echo ""

# ─────────────────────────────────────────────────────────────────────
# Build and run
# ─────────────────────────────────────────────────────────────────────

echo "Building Docker image..."
docker compose build

# Determine compose args
COMPOSE_ARGS="up --abort-on-container-exit --remove-orphans"

if [ "$USE_TTS" = "--with-tts" ]; then
    echo "Starting with XTTS service (GPU required)..."
    COMPOSE_ARGS="--profile tts ${COMPOSE_ARGS}"
fi

echo "Running ${PIPELINE} pipeline..."
echo "═══════════════════════════════════════════════════════════════"

docker compose ${COMPOSE_ARGS}

echo "═══════════════════════════════════════════════════════════════"
echo "Cleaning up..."
docker compose down --remove-orphans

echo "Done!"
echo ""
echo "Check outputs:"
echo "  Video:    output/${PIPELINE}s/${PIPELINE}.mp4"
echo "  Logs:     logs/app.log"
