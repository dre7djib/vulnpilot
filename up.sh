#!/usr/bin/env bash
# Nettoie les fichiers AppleDouble (._*) puis lance docker compose.
set -euo pipefail
cd "$(dirname "$0")"

find . -name '._*' -not -path './.git/*' -delete

docker compose up --build "$@"
