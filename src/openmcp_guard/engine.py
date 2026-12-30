"""Exercise the reference implementation through the real MCP protocol."""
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
from .evidence import Journal

@dataclass(frozen=True)
class Observation:
    decision: str
    executions: int

class Adapter(Protocol):
    async def observe(self, case: Case) -> Observation: ...

def assess(case: Case, observed: Observation) -> dict:
    if (type(observed.executions) is not int or observed.executions < 0
            or observed.decision not in ("allow", "deny")):
        raise ValueError("invalid adapter observation")
    expected_count = 1 if case.expect == "allow" else 0
    passed = observed.decision == case.expect and observed.executions == expected_count
    return {"case": case.name, "expected": case.expect, "observed": observed.decision,
            "executions": observed.executions, "status": "pass" if passed else "fail"}

class ReferenceAdapter:
    def __init__(self, session: ClientSession, journal: Journal):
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
        return Observation(data["decision"], self.journal.observe(case.name, case.tool))

async def run_cases(cases: list[Case], adapter: Adapter) -> list[dict]:
    if not cases or len({case.name for case in cases}) != len(cases):
        raise ValueError("cases must be nonempty with unique names")
    results = []
    for case in cases:
        results.append(assess(case, await adapter.observe(case)))
    return results

async def run_reference(cases: list[Case]) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="openmcp-guard-") as tmp:
        journal = Path(tmp) / "journal.jsonl"
        journal.touch()
        evidence = Journal(journal)
        params = StdioServerParameters(command=sys.executable,
            args=["-I", str(Path(__file__).with_name("reference.py").resolve())],
            env={"GUARD_JOURNAL": str(journal)})
        with anyio.fail_after(60):
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    results = await run_cases(cases, ReferenceAdapter(session, evidence))
            evidence.verify_complete()
        return results
