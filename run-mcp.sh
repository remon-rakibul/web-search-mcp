#!/usr/bin/env bash
# Run the web-search MCP server over HTTP (streamable HTTP) so remote clients
# like Cursor and Windsurf can connect by URL.
#
# Endpoint:  http://127.0.0.1:8000/mcp
# Requires:  SearXNG running first (./run-searxng.sh) on $SEARXNG_URL.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export MCP_TRANSPORT=http
export MCP_HOST="${MCP_HOST:-127.0.0.1}"
export MCP_PORT="${MCP_PORT:-8000}"
export MCP_PATH="${MCP_PATH:-/mcp}"
export SEARXNG_URL="${SEARXNG_URL:-http://localhost:8080}"

echo "Starting MCP (HTTP) on http://${MCP_HOST}:${MCP_PORT}${MCP_PATH}  ->  SearXNG ${SEARXNG_URL}"
exec python "$HERE/server.py"
