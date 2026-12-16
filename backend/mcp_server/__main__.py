"""`python -m mcp_server`: servidor MCP por stdio (depurar con MCP Inspector o `claude mcp add`)."""

from mcp_server.server import mcp

if __name__ == "__main__":
    mcp.run()  # transporte stdio
