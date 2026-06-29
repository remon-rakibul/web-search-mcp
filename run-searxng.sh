#!/usr/bin/env bash
# Start a local SearXNG instance (no Docker) using the source checkout in
# .searxng-src and the JSON-enabled config in searxng/settings.yml.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$HERE/.searxng-src"
VENV="$SRC/venv"

if [ ! -d "$SRC" ]; then
  echo "SearXNG source not found at $SRC."
  echo "Clone + install it first:"
  echo "  git clone --depth 1 https://github.com/searxng/searxng.git $SRC"
  echo "  python3 -m venv $VENV && $VENV/bin/pip install -e $SRC"
  exit 1
fi

export SEARXNG_SETTINGS_PATH="$HERE/searxng/settings.yml"
echo "Starting SearXNG on http://127.0.0.1:8080  (settings: $SEARXNG_SETTINGS_PATH)"
exec "$VENV/bin/python" -m searx.webapp
