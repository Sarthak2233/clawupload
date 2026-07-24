#!/usr/bin/env bash
set -e

# Change directory to the repository root
cd "$(dirname "$0")/../.."

echo -e "\n\x1b[35m=== Triggering Fast Automated Quality Sensors ===\x1b[0m"

# Execute sensors
PYTHONPATH=app python3 harness/sensors/architecture_fitness.py || exit 1
python3 harness/sensors/token_fitness.py || exit 1
