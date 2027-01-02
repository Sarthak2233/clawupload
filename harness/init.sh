#!/usr/bin/env bash
set -e

# Change directory to the repository root
cd "$(dirname "$0")/.."

echo "Initializing ClawUpload Harness System..."

# Create necessary directories
mkdir -p harness/sensors
mkdir -p harness/hooks
mkdir -p harness/logs
mkdir -p harness/state
mkdir -p .agents/rules
mkdir -p .agents/skills
mkdir -p .agents/plans

# Make sure permissions are correct
chmod +x harness/verify.sh
chmod +x harness/sensors/run-fast-sensors.sh
chmod +x harness/hooks/audit-log.sh

echo "Harness directories initialized and scripts made executable."
echo "Prerequisite Check:"

# Check docker
if command -v docker &> /dev/null; then
    echo "  ✔ Docker found."
else
    echo "  ❌ Docker not installed. Install Docker to execute container CLI pipelines."
fi

# Check python
if command -v python3 &> /dev/null; then
    echo "  ✔ Python3 found."
else
    echo "  ❌ Python3 not found."
fi

echo "Harness installation complete."
exit 0
