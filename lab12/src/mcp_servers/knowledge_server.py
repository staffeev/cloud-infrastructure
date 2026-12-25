"""Read-only policy MCP server."""
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP

DATA = Path(os.getenv("KNOWLEDGE_DATA_DIR", "/app/data"))
server = FastMCP("dobrye-ruki-knowledge", host="0.0.0.0", port=8000, stateless_http=True, json_response=True)

@server.tool()
def get_staffing_policy() -> str:
    """Вернуть правила подготовки и проверки расстановки. Входных параметров нет."""
    return (DATA / "staffing_policy.md").read_text(encoding="utf-8")

if __name__ == "__main__":
    server.run(transport="streamable-http")
