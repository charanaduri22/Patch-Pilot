import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel, Field

load_dotenv()


# --- 1. STRUCTURED OUTPUT CONTRACT (Pydantic) ---
class InvestigationReport(BaseModel):
    issue_summary: str = Field(description="1-2 sentence plain-English summary of the bug or task.")
    suspect_file: str = Field(description="Exact repository path of the primary file involved.")
    line_numbers: str = Field(description="Relevant line numbers (e.g. '42-58') or 'Full file'.")
    root_cause: str = Field(description="Technical explanation of the current state and why changes are needed.")
    proposed_fix_plan: str = Field(description="Step-by-step plan to implement the fix safely.")
    confidence: str = Field(description="High, Medium, or Low based on code evidence read.")


# --- 2. BRIDGE MCP TOOL SCHEMAS TO GEMINI ---
def mcp_tools_to_gemini(mcp_tools) -> list[types.Tool]:
    """Converts MCP tool definitions into Gemini FunctionDeclarations."""
    declarations = []
    for tool in mcp_tools:
        schema = dict(tool.input_schema)
        schema.pop("$schema", None)
        schema.pop("title", None)

        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or "",
                parameters_json_schema=schema,
            )
        )
    return [types.Tool(function_declarations=declarations)]


# --- 3. RESILIENT API CALLER ---
def generate_with_retry(client: genai.Client, model: str, contents, config, retries: int = 4):
    """Calls Gemini with exponential backoff on transient 503/429 server spikes."""
    for attempt in range(1, retries + 1):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except (errors.ServerError, errors.ClientError) as exc:
            status = getattr(exc, "code", None)
            if status in (429, 500, 502, 503, 504) and attempt < retries:
                wait_seconds = 2 ** attempt
                time.sleep(wait_seconds)
            else:
                raise


# --- 4. THE AUTONOMOUS AGENT LOOP (With Live UI Event Streaming) ---
async def investigate_issue(
    owner: str,
    repo: str,
    issue_number: int,
    max_steps: int = 8,
    on_event: Optional[Callable[[dict], None]] = None,
) -> InvestigationReport:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Missing GEMINI_API_KEY in .env file!")

    def emit(event: dict):
        if on_event:
            on_event(event)

    client = genai.Client(api_key=api_key)
    model_name = "gemini-3.5-flash-lite"
    server_path = Path(__file__).with_name("github_mcp_server.py")
    server_params = StdioServerParameters(command=sys.executable, args=[str(server_path)])

    system_instruction = (
        "You are PatchPilot, a senior AI software engineer investigating a GitHub issue. "
        "Use your MCP tools step-by-step to: "
        "1) Read the issue details first. "
        "2) Map repository files and inspect the most relevant source files with read_file. "
        "3) Never guess file paths or line numbers—verify them by reading the actual code. "
        "Once you have verified the root cause from the source code, stop calling tools and summarize your findings."
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            mcp_tools_resp = await session.list_tools()
            gemini_tools = mcp_tools_to_gemini(mcp_tools_resp.tools)

            contents: list[types.Content] = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=f"Investigate GitHub issue #{issue_number} in repository {owner}/{repo}."
                        )
                    ],
                )
            ]

            print(f"\n🚀 Starting PatchPilot Investigation on {owner}/{repo}#{issue_number}...\n")

            for step in range(1, max_steps + 1):
                start_time = time.perf_counter()

                response = generate_with_retry(
                    client=client,
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        tools=gemini_tools,
                        temperature=0.1,
                    ),
                )

                latency = time.perf_counter() - start_time
                candidate = response.candidates[0]
                contents.append(candidate.content)

                function_calls = [
                    part.function_call
                    for part in candidate.content.parts
                    if part.function_call
                ]

                if not function_calls:
                    print(f"✅ Step {step} ({latency:.2f}s): Investigation complete! Generating structured report...\n")
                    emit({"type": "complete", "step": step, "latency": round(latency, 2)})
                    break

                tool_response_parts = []
                for fc in function_calls:
                    args = dict(fc.args) if fc.args else {}
                    print(f"🔧 Step {step} ({latency:.2f}s) -> Calling MCP Tool: {fc.name}({args})")

                    mcp_result = await session.call_tool(fc.name, arguments=args)
                    output_text = mcp_result.content[0].text

                    preview = output_text.splitlines()[0] if output_text else "(empty)"
                    print(f"   ↳ Observation: {preview[:100]}...")

                    emit({
                        "type": "tool_call",
                        "step": step,
                        "latency": round(latency, 2),
                        "tool": fc.name,
                        "args": args,
                        "output": output_text,
                    })

                    tool_response_parts.append(
                        types.Part.from_function_response(
                            name=fc.name,
                            response={"result": output_text},
                        )
                    )

                contents.append(types.Content(role="user", parts=tool_response_parts))

            # --- 5. FINAL STRUCTURED REPORT EXTRACTION ---
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text="Now produce the final structured InvestigationReport based strictly on the evidence gathered."
                        )
                    ],
                )
            )

            final_resp = generate_with_retry(
                client=client,
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=InvestigationReport,
                    temperature=0.0,
                ),
            )

            report = InvestigationReport.model_validate_json(final_resp.text)
            print("=" * 60)
            print("📋 FINAL STRUCTURED ROOT-CAUSE REPORT")
            print("=" * 60)
            print(json.dumps(report.model_dump(), indent=2))
            return report


# --- 6. HUMAN-IN-THE-LOOP APPROVED FIX GENERATOR ---
def generate_approved_patch(owner: str, repo: str, issue_number: int, report: InvestigationReport) -> str:
    """Runs ONLY after human approval to draft a GitHub issue reply & proposed code fix."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    client = genai.Client(api_key=api_key)

    prompt = (
        f"You are PatchPilot. A human engineer approved your investigation report for "
        f"{owner}/{repo}#{issue_number}.\n\n"
        f"Report:\n{json.dumps(report.model_dump(), indent=2)}\n\n"
        "Write a concise, developer-ready GitHub triage comment with:\n"
        "1. Root Cause Summary (citing exact file and line numbers)\n"
        "2. Recommended Code Patch / Next Steps in clean Markdown."
    )

    resp = generate_with_retry(
        client=client,
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return resp.text


if __name__ == "__main__":
    asyncio.run(investigate_issue(owner="httpie", repo="cli", issue_number=1553))