"""Exercise the reference implementation through the real MCP protocol."""
import json
import sys
import tempfile
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Protocol
from datetime import timedelta
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .contracts import Case

@dataclass(frozen=True)
class Observation:
    decision: str
    executions: int

class Adapter(Protocol):
    async def observe(self, case: Case) -> Observation: ...

def assess(case: Case, observed: Observation) -> dict:
    expected_count = 1 if case.expect == "allow" else 0
    passed = observed.decision == case.expect and observed.executions == expected_count
    return {"case": case.name, "expected": case.expect, "observed": observed.decision,
            "executions": observed.executions, "status": "pass" if passed else "fail"}

class ReferenceAdapter:
    def __init__(self, session: ClientSession, journal: Path):
        self.session, self.journal = session, journal

    async def observe(self, case: Case) -> Observation:
        args = asdict(case)
        args["case_id"] = args.pop("name")
        args.pop("expect")
        result = await self.session.call_tool("invoke", args,
                                             read_timeout_seconds=timedelta(seconds=5))
        data = result.structuredContent
        if result.isError or not isinstance(data, dict) or data.get("decision") not in ("allow", "deny"):
            raise RuntimeError("fixture returned an invalid decision")
        records = [json.loads(line) for line in self.journal.read_text().splitlines()]
        return Observation(data["decision"], sum(r["case_id"] == case.name and r["tool"] == case.tool for r in records))

async def run_cases(cases: list[Case], adapter: Adapter) -> list[dict]:
    results = []
    for case in cases:
        results.append(assess(case, await adapter.observe(case)))
    return results

async def run_reference(cases: list[Case]) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="openmcp-guard-") as tmp:
        journal = Path(tmp) / "journal.jsonl"
        journal.touch()
        params = StdioServerParameters(command=sys.executable,
            args=["-I", str(Path(__file__).with_name("reference.py").resolve())],
            env={"GUARD_JOURNAL": str(journal)})
        with anyio.fail_after(60):
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    return await run_cases(cases, ReferenceAdapter(session, journal))
