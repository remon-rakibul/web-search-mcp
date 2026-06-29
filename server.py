import os

import httpx
from fastmcp import FastMCP

mcp = FastMCP(name="Web Search")

# URL of a SearXNG instance with the JSON API enabled (search.formats: [..., json]).
# Defaults to a locally self-hosted instance (see docker-compose.yml).
SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://localhost:8080").rstrip("/")


@mcp.tool
async def web_search(
    query: str,
    num_results: int = 5,
    categories: str | None = None,   # e.g. "general", "news", "science", "it"
    language: str | None = None,     # e.g. "en", "de", "all"
    time_range: str | None = None,   # "day" | "month" | "year"
    pageno: int = 1,
) -> list[dict]:
    """Search the web via SearXNG and return a list of results.

    Each result is a dict with `title`, `url`, and `content` (the snippet).
    Use `categories`, `language`, and `time_range` to filter, and `pageno`
    to page through more results.
    """
    params: dict[str, object] = {
        "q": query,
        "format": "json",
        "pageno": pageno,
    }
    if categories:
        params["categories"] = categories
    if language:
        params["language"] = language
    if time_range:
        params["time_range"] = time_range

    headers = {"User-Agent": "web-search-mcp/0.1 (+https://github.com/)"}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{SEARXNG_URL}/search", params=params, headers=headers
        )

    if resp.status_code == 403:
        raise RuntimeError(
            f"SearXNG at {SEARXNG_URL} returned 403 for the JSON API. "
            "Enable it by adding 'json' to `search.formats` in settings.yml "
            "and restarting the instance."
        )
    resp.raise_for_status()

    results = resp.json().get("results", [])
    return [
        {
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "content": r.get("content", ""),
        }
        for r in results[:num_results]
    ]


if __name__ == "__main__":
    # Local clients (Claude Desktop / Claude Code) launch this over stdio (default).
    # For a server deployment, set MCP_TRANSPORT=http and remote clients connect
    # over HTTP at http://<host>:<port><path>.
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        mcp.run()
    else:
        mcp.run(
            transport=transport,  # "http" (streamable HTTP) or "sse"
            host=os.environ.get("MCP_HOST", "127.0.0.1"),
            port=int(os.environ.get("MCP_PORT", "8000")),
            path=os.environ.get("MCP_PATH", "/mcp"),
        )
