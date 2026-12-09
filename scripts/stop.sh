#!/usr/bin/env bash
# Stops Survey Hub. Your data is kept in a Docker volume.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose stop
echo "Survey Hub stopped. Your data is kept."
