"""Starts the MCP server and calls its tool, like an AI app would.

Run from the project root:
    python examples/call_mcp_tool.py
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "second_opinion.api.mcp_server"],
    cwd=PROJECT_ROOT,
)


async def main() -> None:
    application = json.loads((PROJECT_ROOT / "examples/lending_application.json").read_text())

    async with Client(SERVER) as client:
        tools = await client.list_tools()
        print("Tools:", [tool.name for tool in tools.tools])

        result = await client.call_tool("score_loan", {"application": application})
        print("\nA normal loan")
        print(json.dumps(result.structured_content, indent=2) if not result.is_error else result.content)

        result = await client.call_tool("score_loan", {"application": {**application, "age": 67}})
        print("\nThe same loan with an age added")
        print("Refused:", result.is_error)
        print(result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
