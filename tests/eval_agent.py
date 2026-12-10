import asyncio
import json
import sys
import time
from pathlib import Path

# Allow importing from src/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from agent import investigate_issue

# Golden benchmark cases with ground-truth expectations
EVAL_CASES = [
    {
        "name": "HTTPie Setup Migration Check",
        "owner": "httpie",
        "repo": "cli",
        "issue_number": 1553,
        "expected_file_keywords": ["setup.cfg", "setup.py"],
        "must_call_tools": ["get_issue_details", "read_file"],
    },
    {
        "name": "FastAPI Initial Issue Triage",
        "owner": "fastapi",
        "repo": "fastapi",
        "issue_number": 1,
        "expected_file_keywords": ["fastapi", "README", "pyproject", "setup"],
        "must_call_tools": ["get_issue_details"],
    },
]


async def run_evals():
    print("\n🧪 Running PatchPilot MCP Automated Evaluation Suite...\n")
    results = []

    for case in EVAL_CASES:
        called_tools = []
        start = time.perf_counter()

        def track_event(event: dict):
            if event["type"] == "tool_call":
                called_tools.append(event["tool"])

        report = await investigate_issue(
            owner=case["owner"],
            repo=case["repo"],
            issue_number=case["issue_number"],
            max_steps=6,
            on_event=track_event,
        )
        duration = round(time.perf_counter() - start, 2)

        # Check 1: Did the agent invoke mandatory MCP tools?
        tools_ok = all(t in called_tools for t in case["must_call_tools"])

        # Check 2: Did the agent ground its suspect_file in real repo files?
        file_ok = any(
            kw.lower() in report.suspect_file.lower()
            for kw in case["expected_file_keywords"]
        )

        # Check 3: Did Pydantic return non-empty, valid fields?
        schema_ok = bool(report.issue_summary and report.root_cause and report.confidence)

        passed = tools_ok and file_ok and schema_ok
        results.append(
            {
                "case": case["name"],
                "passed": passed,
                "latency_sec": duration,
                "steps": len(called_tools),
                "tools_used": called_tools,
                "suspect_file": report.suspect_file,
                "confidence": report.confidence,
            }
        )

    print("\n" + "=" * 65)
    print("📊 EVALUATION BENCHMARK SUMMARY")
    print("=" * 65)
    print(json.dumps(results, indent=2))

    pass_count = sum(1 for r in results if r["passed"])
    print(f"\nScore: {pass_count}/{len(results)} test cases passed.\n")


if __name__ == "__main__":
    asyncio.run(run_evals())