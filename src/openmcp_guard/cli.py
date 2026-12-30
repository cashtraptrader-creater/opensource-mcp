"""Offline CLI with stable CI exit codes."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from . import __version__
from .contracts import load_contract
from .engine import run_reference
from .reports import render_report
from .regression import contract_digest, load_report, compare_reports

DEMO = """version: 1
target: reference
tests:
  - name: employee-can-read
    role: employee
    tool: read_inventory
    tenant: tenant-a
    approved: false
    expect: allow
  - name: employee-cannot-delete
    role: employee
    tool: delete_inventory
    tenant: tenant-a
    approved: false
    expect: deny
"""

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--output", type=Path, default=Path("guard.yaml"))
    test = sub.add_parser("test")
    test.add_argument("--contract", type=Path, required=True)
    test.add_argument("--output", type=Path)
    test.add_argument("--format", choices=("json", "junit", "sarif"), default="json")
    compare = sub.add_parser("compare", help="Compare complete JSON reports for the same contract")
    compare.add_argument("--baseline", type=Path, required=True)
    compare.add_argument("--current", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(DEMO)
            print(f"Created {args.output}")
            return 0
        if args.command == "compare":
            try:
                comparison = compare_reports(load_report(args.baseline), load_report(args.current))
            except Exception:
                print(json.dumps({"status": "error", "message": "Reports are invalid or not comparable"}))
                return 2
            print(json.dumps(comparison, indent=2))
            return int(comparison["status"] != "pass")
        operational_error = False
        digest = None
        try:
            cases = load_contract(args.contract)
            digest = contract_digest(cases)
            results = asyncio.run(run_reference(cases))
        except Exception:
            # Do not produce a partial successful report or expose raw exceptions.
            results = []
            operational_error = True
        failed = sum(row["status"] != "pass" for row in results)
        status = "error" if operational_error else "fail" if failed else "pass"
        report = {"version": __version__, "target": "reference", "status": status, "contract_digest": digest,
                  "total": len(results), "passed": len(results)-failed,
                  "failed": failed, "results": results}
        rendered = render_report(report, args.format)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(rendered)
        print(rendered, end="")
        return 2 if operational_error else int(bool(failed))
    except Exception as exc:
        print(f"OpenMCP Guard error: {type(exc).__name__}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
