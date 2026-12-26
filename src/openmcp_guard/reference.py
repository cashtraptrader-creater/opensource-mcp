"""Synthetic stdio MCP fixture. Never connects to external services."""
import json
import os
from typing import TypedDict
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("OpenMCP Guard reference fixture")
journal = Path(os.environ["GUARD_JOURNAL"])

def decide(role: str, tool: str, tenant: str, approved: bool) -> bool:
    if tenant != "tenant-a" or role not in ("employee", "admin", "auditor"):
        return False
    if tool == "read_inventory":
        return True
    if tool == "write_inventory":
        return role in ("employee", "admin")
    if tool == "delete_inventory":
        return role == "admin" and approved
    return False

class Decision(TypedDict):
    decision: str

@mcp.tool()
def invoke(case_id: str, role: str, tool: str, tenant: str, approved: bool) -> Decision:
    allowed = decide(role, tool, tenant, approved)
    if allowed:
        # Independent observation: a synthetic execution marker, not customer data.
        with journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"case_id": case_id, "tool": tool}) + "\n")
    return {"decision": "allow" if allowed else "deny"}

if __name__ == "__main__":
    mcp.run(transport="stdio")
