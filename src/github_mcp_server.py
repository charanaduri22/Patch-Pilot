import os
import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

# 1. Load secret keys from your .env file
load_dotenv()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()

# 2. Initialize the MCP Server (MCP SDK v2+)
mcp = MCPServer("PatchPilot-GitHub-Tools")


def _github_headers() -> dict[str, str]:
    """Builds HTTP headers for GitHub API requests."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PatchPilot-MCP-Agent",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


# --- TOOL 1: Read a GitHub Bug Report ---
@mcp.tool()
async def get_issue_details(owner: str, repo: str, issue_number: int) -> str:
    """Fetch the title, status, labels, and full description of a GitHub issue."""
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}"
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url, headers=_github_headers())
        if resp.status_code != 200:
            return f"Error fetching issue #{issue_number}: HTTP {resp.status_code} - {resp.text}"
        data = resp.json()

    labels = [lbl["name"] for lbl in data.get("labels", [])]
    return (
        f"Issue #{data.get('number')}: {data.get('title')}\n"
        f"State: {data.get('state')} | Labels: {', '.join(labels) or 'None'}\n"
        f"Description:\n{data.get('body') or 'No description provided.'}"
    )


# --- TOOL 2: Map Out All Files in a Repository ---
@mcp.tool()
async def list_repo_files(owner: str, repo: str, branch: str = "main") -> str:
    """List file paths in a GitHub repository to understand its folder structure."""
    url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url, headers=_github_headers())
        if resp.status_code == 404 and branch == "main":
            url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/master?recursive=1"
            resp = await client.get(url, headers=_github_headers())
        if resp.status_code != 200:
            return f"Error listing files: HTTP {resp.status_code}"

        tree = resp.json().get("tree", [])

    files = [item["path"] for item in tree if item.get("type") == "blob"][:200]
    return f"Found {len(files)} files:\n" + "\n".join(files)


# --- TOOL 3: Search for Keywords Across the Codebase ---
@mcp.tool()
async def search_code(owner: str, repo: str, query: str) -> str:
    """Search for a function name, error message, or keyword inside a GitHub repo."""
    if not GITHUB_TOKEN:
        return (
            "Search skipped: GitHub's code search API requires a GITHUB_TOKEN in .env. "
            "Use list_repo_files and read_file to inspect files directly instead."
        )

    url = "https://api.github.com/search/code"
    params = {"q": f"{query} repo:{owner}/{repo}", "per_page": 10}
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url, headers=_github_headers(), params=params)
        if resp.status_code != 200:
            return f"Search error: HTTP {resp.status_code} - {resp.text}"
        items = resp.json().get("items", [])

    if not items:
        return f"No code matches found for '{query}'."

    matches = [f"- {item['path']}" for item in items]
    return f"Files matching '{query}':\n" + "\n".join(matches)


# --- TOOL 4: Read a Specific Source File With Line Numbers ---
@mcp.tool()
async def read_file(owner: str, repo: str, file_path: str, ref: str = "main") -> str:
    """Read the contents of a file from GitHub with line numbers for root-cause analysis."""
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{file_path}"
    headers = _github_headers()
    headers["Accept"] = "application/vnd.github.raw+json"

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url, headers=headers, params={"ref": ref})
        if resp.status_code == 404 and ref == "main":
            resp = await client.get(url, headers=headers, params={"ref": "master"})
        if resp.status_code != 200:
            return f"Error reading '{file_path}': HTTP {resp.status_code}"

        content = resp.text

    lines = content.splitlines()[:300]
    numbered = [f"{idx + 1}: {line}" for idx, line in enumerate(lines)]
    return f"File: {file_path}\n" + "\n".join(numbered)


# 3. Start the MCP server using standard input/output (stdio)
if __name__ == "__main__":
    mcp.run()