"""Compare complete reports for the same semantic security contract.

A matching digest identifies the contract, not the authenticity of the report.
Only compare reports obtained from trusted test runs.
"""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import os
import stat
from .contracts import Case

MAX_REPORT = 512 * 1024
NAME = re.compile(r"[A-Za-z0-9_-]{1,80}")
DIGEST = re.compile(r"[a-f0-9]{64}")

def contract_digest(cases: list[Case]) -> str:
    canonical = json.dumps([asdict(c) for c in sorted(cases, key=lambda c: c.name)],
                           sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value

def load_report(path: Path) -> dict:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("report must be a regular file")
        data = stream.read(MAX_REPORT + 1)
    if len(data) > MAX_REPORT:
        raise ValueError("report exceeds limit")
    return validate_report(json.loads(data, object_pairs_hook=unique_pairs))

def validate_report(report: dict) -> dict:
    if not isinstance(report, dict) or set(report) != {
            "version", "target", "contract_digest", "status", "total", "passed", "failed", "results"}:
        raise ValueError("unsupported report schema")
    if (report["target"] != "reference" or not isinstance(report["version"], str)
            or not isinstance(report["contract_digest"], str)
            or not DIGEST.fullmatch(report["contract_digest"])):
        raise ValueError("invalid report metadata")
    rows = report["results"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 200:
        raise ValueError("incomplete report")
    ids = set()
    failures = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"case", "expected", "observed", "executions", "status"}:
            raise ValueError("invalid result")
        name = row["case"]
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in ids:
            raise ValueError("invalid or duplicate case identifier")
        ids.add(name)
        if (row["expected"] not in ("allow", "deny") or row["observed"] not in ("allow", "deny")
                or type(row["executions"]) is not int or row["executions"] < 0):
            raise ValueError("invalid result decision")
        matches = row["expected"] == row["observed"] and row["executions"] == int(row["expected"] == "allow")
        if row["status"] != ("pass" if matches else "fail"):
            raise ValueError("result contradicts evidence")
        failures += int(not matches)
    for key, expected in (("total", len(rows)), ("failed", failures), ("passed", len(rows)-failures)):
        if type(report[key]) is not int or report[key] != expected:
            raise ValueError("inconsistent report totals")
    if report["status"] != ("fail" if failures else "pass"):
        raise ValueError("incomplete or inconsistent report status")
    return report

def compare_reports(baseline: dict, current: dict) -> dict:
    baseline, current = validate_report(baseline), validate_report(current)
    if (baseline["contract_digest"] != current["contract_digest"]
            or baseline["target"] != current["target"]):
        raise ValueError("reports use different security contracts")
    older = {row["case"]: row for row in baseline["results"]}
    newer = {row["case"]: row for row in current["results"]}
    if (older.keys() != newer.keys()
            or any(older[k]["expected"] != newer[k]["expected"] for k in older)):
        raise ValueError("case sets or expectations differ")
    regressions = sorted(k for k in older if older[k]["status"] == "pass" and newer[k]["status"] == "fail")
    improvements = sorted(k for k in older if older[k]["status"] == "fail" and newer[k]["status"] == "pass")
    existing_failures = sorted(k for k in older if older[k]["status"] == newer[k]["status"] == "fail")
    return {"status": "fail" if current["failed"] else "pass",
            "target": current["target"], "contract_digest": current["contract_digest"],
            "baseline_version": baseline["version"], "current_version": current["version"],
            "regressions": regressions, "improvements": improvements, "existing_failures": existing_failures}
