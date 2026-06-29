"""Use the SearXNG web-search MCP server inside a LangGraph agent.

What this shows:
  - Connect to the MCP server with langchain-mcp-adapters
  - Turn its `web_search` tool into a LangChain tool
  - Hand the tool to a LangGraph ReAct agent backed by Claude

Prerequisites:
  pip install langgraph "langchain[anthropic]" langchain-mcp-adapters
  export ANTHROPIC_API_KEY=sk-ant-...        # for the Claude model
  # And SearXNG must be running (see the project README: ./run-searxng.sh)

Run:
  python examples/langgraph_agent.py "what is the model context protocol?"
"""

import asyncio
import os
import sys
from pathlib import Path

from langchain.chat_models import init_chat_model
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

# Absolute path to this repo's server.py so the adapter can launch it.
SERVER_PY = str(Path(__file__).resolve().parent.parent / "server.py")

# How to reach the MCP server. Two transports:
#
# A) stdio (default below): the adapter launches `python server.py` for you.
#    Simplest — nothing to start separately except SearXNG.
#
# B) streamable_http: connect to an already-running server started with
#    MCP_TRANSPORT=http (see DEPLOYMENT.md). Swap the dict for:
#       "web-search": {"url": "http://localhost:8000/mcp",
#                       "transport": "streamable_http"}
MCP_SERVERS = {
    "web-search": {
        "command": sys.executable,          # the same Python running this script
        "args": [SERVER_PY],
        "transport": "stdio",
        "env": {"SEARXNG_URL": os.environ.get("SEARXNG_URL", "http://localhost:8080")},
    }
}


async def main(question: str) -> None:
    client = MultiServerMCPClient(MCP_SERVERS)
    tools = await client.get_tools()           # -> [web_search] as a LangChain tool

    model = init_chat_model("anthropic:claude-opus-4-8")
    agent = create_react_agent(model, tools)

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": question}]}
    )
    # Print the final assistant message.
    print(result["messages"][-1].content)


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What is the Model Context Protocol? Cite sources."
    asyncio.run(main(q))
