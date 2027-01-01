#!/usr/bin/env bash
set -e

# Change directory to the repository root
cd "$(dirname "$0")/.."

echo -e "\x1b[34;1m=========================================================="
echo "          CLAWUPLOAD THREE-LAYER VERIFICATION GATE        "
echo -e "==========================================================\x1b[0m"

# -----------------------------------------------------------------------------
# LAYER 1: STATIC CHECKERS & ARCHITECTURAL SENSORS
# -----------------------------------------------------------------------------
echo -e "\n\x1b[36;1m[LAYER 1] Running Static Checkers and Fitness Sensors...\x1b[0m"

# Try running ruff linting
if command -v ruff &> /dev/null; then
    echo "Running Ruff linter..."
    ruff check app/ --ignore E501
else
    echo -e "\x1b[33m[INFO] Ruff linter not found in host environment. Install via: pip install ruff\x1b[0m"
fi

# Try running mypy typing
if command -v mypy &> /dev/null; then
    echo "Running MyPy type checker..."
    mypy app/
else
    echo -e "\x1b[33m[INFO] MyPy type checker not found in host environment. Install via: pip install mypy\x1b[0m"
fi

# Type-check client PWA when dependencies are installed
if [ -x "client/node_modules/.bin/tsc" ]; then
    echo "Running client TypeScript check..."
    (cd client && ./node_modules/.bin/tsc --noEmit)
fi

# Run custom layering and architecture fitness sensors
PYTHONPATH=app python3 harness/sensors/architecture_fitness.py
python3 harness/sensors/token_fitness.py
python3 harness/sensors/catalog_fitness.py
python3 harness/sensors/canon_yaml_fitness.py
python3 harness/sensors/episode_standards_fitness.py
python3 harness/sensors/pairing_fitness.py
python3 harness/sensors/compute_hub_fitness.py
python3 harness/sensors/runpod_safety_fitness.py
python3 harness/sensors/client_fitness.py

# -----------------------------------------------------------------------------
# LAYER 2: RUNTIME INTEGRATION & UNIT TESTS
# -----------------------------------------------------------------------------
echo -e "\n\x1b[36;1m[LAYER 2] Running PyTest Integration and Unit Tests...\x1b[0m"

PYTEST_BIN="pytest"
if [ -f "venv/bin/pytest" ]; then
    PYTEST_BIN="venv/bin/pytest"
fi

if command -v "$PYTEST_BIN" &> /dev/null; then
    echo "Running unit tests with pytest..."
    PYTHONPATH=app "$PYTEST_BIN" --maxfail=1
else
    # Try via docker container
    echo "Pytest not found locally, executing test verification inside container..."
    DOCKER_COMPOSE="docker compose"
    if ! docker compose version >/dev/null 2>&1 && command -v docker-compose >/dev/null 2>&1; then
        DOCKER_COMPOSE="docker-compose"
    fi
    $DOCKER_COMPOSE run --rm clawupload python -m pytest --maxfail=1
fi

# -----------------------------------------------------------------------------
# LAYER 3: UI & CONTAINER SMOKE CHECKS
# -----------------------------------------------------------------------------
echo -e "\n\x1b[36;1m[LAYER 3] Executing Container System Smoke Checks...\x1b[0m"

# 1. Run cli status via unified launcher or fallback to local venv
echo "Checking CLI status tool..."
if ! ./run.sh status > /dev/null 2>&1; then
    echo "Docker container check unavailable, verifying CLI status via venv..."
    PYTHONPATH=app venv/bin/python -m cli.main status > /dev/null
fi

# 2. Check playlists listing command
echo "Checking CLI list playlists configuration parsing..."
if ! ./run.sh list playlists > /dev/null 2>&1; then
    echo "Docker container check unavailable, verifying CLI list playlists via venv..."
    PYTHONPATH=app venv/bin/python -m cli.main list playlists > /dev/null
fi

echo -e "\n\x1b[32;1m▲▲▲ All Three Verification Gate Layers Passed Successfully! ▲▲▲\x1b[0m"
exit 0
