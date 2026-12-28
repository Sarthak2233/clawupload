#!/bin/bash
set -euo pipefail

# ═══════════════════════════════════════════════════════════════
# ClawUpload - Unified Studio Runner
# ═══════════════════════════════════════════════════════════════

if [ $# -eq 0 ]; then
    echo "Usage: [SKIP_BUILD=1] ./run.sh [--with-tts] <cli-command | bash>"
    echo ""
    echo "Examples:"
    echo "  ./run.sh status                                 # Show studio status"
    echo "  SKIP_BUILD=1 ./run.sh list playlists            # Skip docker build for fast commands"
    echo "  ./run.sh run --pipeline shorts --channel TECH --from-file"
    echo "  ./run.sh scheduler status                       # Show per-channel farmer status"
    echo "  ./run.sh --with-tts run --pipeline shorts --channel TECH --from-file"
    echo "  ./run.sh bash                                   # Open shell inside container"
    exit 0
fi

# Load .env if exists for local docker-compose use
if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

# Filter --with-tts cleanly without leaving an empty argument
USE_TTS=""
ARGS=()
for arg in "$@"; do
    if [ "$arg" = "--with-tts" ]; then
        USE_TTS="--profile tts"
    else
        ARGS+=("$arg")
    fi
done

# Detect correct docker compose command
if docker compose version >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
else
    echo "Error: Neither 'docker compose' nor 'docker-compose' was found." >&2
    exit 1
fi

# Build image unless SKIP_BUILD=1
if [ "${SKIP_BUILD:-0}" != "1" ]; then
    $DOCKER_COMPOSE build
fi

# If the first argument is "bash", open an interactive shell
if [ "${ARGS[0]:-}" = "bash" ]; then
    $DOCKER_COMPOSE run --rm clawupload bash
    exit 0
fi

# Pass remaining arguments to the studio CLI inside the container
if [ ${#ARGS[@]} -gt 0 ]; then
    echo "Executing: studio ${ARGS[*]}"
    # shellcheck disable=SC2086
    $DOCKER_COMPOSE $USE_TTS run --rm clawupload studio "${ARGS[@]}"
else
    echo "Starting default pipeline..."
    # shellcheck disable=SC2086
    $DOCKER_COMPOSE $USE_TTS up --abort-on-container-exit
fi
