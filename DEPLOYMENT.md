# Deploying web-search-mcp on a server

This guide takes the project from a laptop dev setup to a always-on server that
remote MCP clients can connect to over HTTPS.

## Architecture

Two long-running services on the host:

```
                         ┌─────────────────────────────────────────────┐
  MCP client  ──HTTPS──► │  Caddy/nginx  ──► MCP server ──► SearXNG      │
  (Claude etc.)          │   :443           127.0.0.1:8000  127.0.0.1:8080│
                         └─────────────────────────────────────────────┘
```

1. **SearXNG** — the search backend, bound to `127.0.0.1:8080` (never exposed
   publicly), with the JSON API enabled.
2. **MCP server** (`server.py`) — runs in **HTTP transport** mode, bound to
   `127.0.0.1:8000`, talking to SearXNG via `SEARXNG_URL`.
3. **Reverse proxy** (Caddy or nginx) — terminates TLS on `:443`, adds auth, and
   forwards to the MCP server. This is the only thing exposed to the internet.

Key idea: `server.py` already supports HTTP transport via env vars
(`MCP_TRANSPORT=http`, `MCP_HOST`, `MCP_PORT`, `MCP_PATH`) — no code changes
needed to deploy.

---

## Prerequisites

- A Linux server with a public IP and a domain name pointed at it (for TLS).
- `git`, Python 3.10+, and [`uv`](https://docs.astral.sh/uv/) installed.
- Docker (recommended for SearXNG) **or** the native SearXNG install.
- Ports `80`/`443` open for the reverse proxy. Keep `8080`/`8000` firewalled.

Put the project at `/opt/web-search-mcp` (any path works; adjust the unit files):

```bash
sudo git clone <your-repo-or-copy> /opt/web-search-mcp
cd /opt/web-search-mcp
```

---

## Step 1 — Run SearXNG (the backend)

### Option A: Docker (recommended for servers)

```bash
cd /opt/web-search-mcp
docker compose up -d
```

`docker-compose.yml` mounts `searxng/settings.yml` (JSON enabled) and publishes
`8080`. **Restrict it to localhost** so the JSON API isn't world-readable — edit
the port mapping in `docker-compose.yml`:

```yaml
    ports:
      - "127.0.0.1:8080:8080"
```

Then `docker compose up -d` again.

### Option B: Native + systemd

Install once (same two-step install as the README), then run it as a service:

```bash
sudo useradd --system --no-create-home searxng || true
sudo cp deploy/searxng.service /etc/systemd/system/searxng.service
# review paths/user inside the unit, then:
sudo systemctl daemon-reload
sudo systemctl enable --now searxng
```

### Verify (either option)

```bash
curl -s -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:8080/search?q=test&format=json'
# expect: 200
```

### Production hardening for SearXNG

In `searxng/settings.yml`:

- Set a **unique** `server.secret_key` (`openssl rand -hex 32`).
- Since only the local MCP server calls it, keep `bind_address: "127.0.0.1"`.
- The bundled config sets `limiter: false`, which is fine **because the endpoint
  is localhost-only**. If you ever expose SearXNG, turn the limiter on.

---

## Step 2 — Run the MCP server (HTTP transport)

```bash
sudo useradd --system --no-create-home mcp || true
sudo cp deploy/web-search-mcp.service /etc/systemd/system/web-search-mcp.service
# review User / WorkingDirectory / env / uv path inside the unit, then:
sudo systemctl daemon-reload
sudo systemctl enable --now web-search-mcp
```

The unit sets:

```
MCP_TRANSPORT=http
MCP_HOST=127.0.0.1
MCP_PORT=8000
MCP_PATH=/mcp
SEARXNG_URL=http://127.0.0.1:8080
```

Check it's alive (400 to a bare GET is expected — it means the MCP server is up
and waiting for a proper handshake):

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp   # expect: 400
journalctl -u web-search-mcp -f                                       # live logs
```

> Want to run it manually instead of systemd?
> `MCP_TRANSPORT=http MCP_PORT=8000 SEARXNG_URL=http://127.0.0.1:8080 uv run server.py`

---

## Step 3 — Reverse proxy + HTTPS + auth

The MCP HTTP endpoint has **no built-in auth**, so do not expose
`127.0.0.1:8000` directly. Put a reverse proxy in front that adds TLS and a
token.

### Caddy (easiest — automatic Let's Encrypt TLS)

```bash
sudo apt install caddy          # or per https://caddyserver.com/docs/install
# edit deploy/Caddyfile: set your domain and a long random bearer token
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
sudo systemctl restart caddy
```

See `deploy/Caddyfile` — it terminates HTTPS and rejects requests without
`Authorization: Bearer <token>`.

### nginx (if you already run it)

```nginx
server {
    listen 443 ssl;
    server_name mcp.example.com;
    # ssl_certificate / ssl_certificate_key from certbot

    location /mcp {
        if ($http_authorization != "Bearer REPLACE_WITH_A_LONG_RANDOM_TOKEN") {
            return 401;
        }
        proxy_pass         http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header   Host $host;
        proxy_set_header   Connection "";
        proxy_buffering    off;   # important for streaming responses
        proxy_read_timeout 3600s;
    }
}
```

`proxy_buffering off` matters: MCP streamable-HTTP / SSE responses must not be
buffered by the proxy.

---

## Step 4 — Connect a remote client

Point your MCP client at the public URL with the bearer token. Example for a
client that supports remote HTTP MCP servers:

```json
{
  "mcpServers": {
    "web-search": {
      "transport": "http",
      "url": "https://mcp.example.com/mcp",
      "headers": { "Authorization": "Bearer REPLACE_WITH_A_LONG_RANDOM_TOKEN" }
    }
  }
}
```

For Claude Code:

```bash
claude mcp add --transport http web-search https://mcp.example.com/mcp \
  --header "Authorization: Bearer REPLACE_WITH_A_LONG_RANDOM_TOKEN"
```

---

## Operations

| Task                 | Command                                            |
|----------------------|----------------------------------------------------|
| Logs (MCP)           | `journalctl -u web-search-mcp -f`                  |
| Logs (SearXNG)       | `journalctl -u searxng -f` or `docker compose logs -f` |
| Restart MCP          | `sudo systemctl restart web-search-mcp`            |
| Restart SearXNG      | `sudo systemctl restart searxng` / `docker compose restart` |
| Update code          | `git pull` → `sudo systemctl restart web-search-mcp` |
| Update SearXNG (Docker) | `docker compose pull && docker compose up -d`   |

---

## Security checklist

- [ ] SearXNG bound to `127.0.0.1` only (not `0.0.0.0`).
- [ ] MCP server bound to `127.0.0.1` only; public access via the proxy.
- [ ] Reverse proxy enforces a strong bearer token (or mTLS / VPN).
- [ ] TLS enabled (Caddy auto, or certbot for nginx).
- [ ] Firewall allows only `80`/`443` inbound; `8000`/`8080` closed.
- [ ] Unique `server.secret_key` in `searxng/settings.yml`.
- [ ] Services run as non-root system users (`mcp`, `searxng`).

---

## Troubleshooting

- **Client can't connect, proxy returns 502** — MCP server isn't running or is on
  a different port. Check `systemctl status web-search-mcp` and `curl
  127.0.0.1:8000/mcp` (expect 400).
- **Responses hang / truncate** — proxy is buffering. Set `proxy_buffering off`
  (nginx); Caddy streams by default.
- **Tool returns 403** — SearXNG JSON format disabled; confirm `search.formats`
  includes `json` and restart SearXNG.
- **401 from the proxy** — token mismatch between the proxy config and the client
  `Authorization` header.

See `README.md` for the local (no-server) workflow and the `web_search` tool
parameters.
