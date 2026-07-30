#!/bin/bash
set -euo pipefail

# ═══════════════════════════════════════════════════════════════
# ClawUpload - Unified Studio Runner
# ═══════════════════════════════════════════════════════════════

# Default to help if no args provided
if [ $# -eq 0 ]; then
    echo "Usage: ./run.sh [cli-command | --with-tts]"
    echo ""
    echo "Examples:"
    echo "  ./run.sh status                     # Show studio status"
    echo "  ./run.sh run --pipeline shorts      # Run shorts pipeline"
    echo "  ./run.sh --with-tts                 # Start with XTTS service"
    echo "  ./run.sh bash                       # Open shell inside container"
    exit 0
fi

# Load .env if exists for local docker-compose use
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Check for --with-tts flag
USE_TTS=""
if [[ "$*" == *"--with-tts"* ]]; then
    USE_TTS="--profile tts"
    # Remove --with-tts from the arguments passed to the CLI
    set -- "${@/--with-tts/}"
fi

# Detect correct docker compose command
if docker compose version >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
else
    echo "Error: Neither 'docker compose' nor 'docker-compose' was found." >&2
    exit 1
fi

# Build image
$DOCKER_COMPOSE build

# If the first argument is "bash", open an interactive shell
if [ "${1:-}" = "bash" ]; then
    $DOCKER_COMPOSE run --rm clawupload bash
    exit 0
fi

# If arguments are provided, pass them to the studio CLI inside the container
# Otherwise, run the default main.py entry point
if [ $# -gt 0 ]; then
    echo "Executing: studio $*"
    $DOCKER_COMPOSE $USE_TTS run --rm clawupload studio "$@"
else
    echo "Starting default pipeline..."
    $DOCKER_COMPOSE $USE_TTS up --abort-on-container-exit
fi

