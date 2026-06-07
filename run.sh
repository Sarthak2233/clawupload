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

# Build image
docker compose build

# If the first argument is "bash", open an interactive shell
if [ "${1:-}" = "bash" ]; then
    docker compose run --rm clawupload bash
    exit 0
fi

# If arguments are provided, pass them to the studio CLI inside the container
# Otherwise, run the default main.py entry point
if [ $# -gt 0 ]; then
    echo "Executing: studio $*"
    docker compose $USE_TTS run --rm clawupload studio "$@"
else
    echo "Starting default pipeline..."
    docker compose $USE_TTS up --abort-on-container-exit
fi
