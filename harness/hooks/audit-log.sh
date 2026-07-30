#!/usr/bin/env bash

# Change directory to the repository root
cd "$(dirname "$0")/../.."

mkdir -p harness/logs

# Log timestamp and shell parameters
TIMESTAMP=$(date +"%Y-%m-%d %H:%M:%S")
echo "[${TIMESTAMP}] Shell executed with parameters: $*" >> harness/logs/audit.log
