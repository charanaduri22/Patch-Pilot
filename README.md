\# ⚡ PatchPilot MCP — Autonomous GitHub Issue Investigator



An end-to-end \*\*Model Context Protocol (MCP)\*\* agent powered by \*\*Gemini\*\* that autonomously investigates GitHub issues, inspects live repository files, validates root causes via \*\*Pydantic\*\* structured outputs, and enforces a \*\*Human-in-the-Loop (HITL)\*\* approval gate before drafting patches.



\## Architecture



```text

\[Streamlit Obsidian Dev UI] ──► \[ReAct Agent Orchestrator (src/agent.py)]

&#x20;                                     │

&#x20;                       MCP over stdio (JSON-RPC)

&#x20;                                     ▼

&#x20;                    \[GitHub MCP Tool Server (src/github\_mcp\_server.py)]

&#x20;                       ├── get\_issue\_details()

&#x20;                       ├── list\_repo\_files()

&#x20;                       ├── search\_code()

&#x20;                       └── read\_file()  ──► GitHub REST API

