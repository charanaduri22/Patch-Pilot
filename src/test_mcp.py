import asyncio
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    # Tell the MCP client how to start your server as a background subprocess
    server_params = StdioServerParameters(
        command=sys.executable,  # Uses your active .venv python.exe automatically
        args=["src/github_mcp_server.py"],
    )

    print("Connecting to PatchPilot MCP Server...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # 1. Perform the MCP handshake
            await session.initialize()

            # 2. Ask the server what tools it offers
            tools_response = await session.list_tools()
            tool_names = [t.name for t in tools_response.tools]
            print(f"\nDiscovered {len(tool_names)} MCP Tools: {tool_names}")

            # 3. Call 'get_issue_details' on a real public GitHub issue (FastAPI #1)
            print("\nCalling tool: get_issue_details(owner='tiangolo', repo='fastapi', issue_number=1)...")
            result = await session.call_tool(
                "get_issue_details",
                arguments={"owner": "tiangolo", "repo": "fastapi", "issue_number": 1},
            )
            print("\n--- Tool Output ---")
            print(result.content[0].text[:400] + "...\n")


if __name__ == "__main__":
    asyncio.run(main())